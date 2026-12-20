#!/usr/bin/env python3
# Transfer one committed operation at a time under external writer ownership.
"""Offline, idempotent maintenance independent of the operation's outcome."""

import sqlite3

from compute_ops.core.state.history_transfer import TRANSFER_GROUPS
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, transaction
from compute_ops.core.state.values import checked_integer


class ArchiveError(StateError):
    """Maintenance failed; recheck state without repeating provider actions."""


def archived_at(db: sqlite3.Connection, op_id: str) -> int | None:
    """Probe a historical operation by key without scanning unrelated evidence."""
    row = db.execute(
        "SELECT archived_at FROM history_operation WHERE op_id = ?",
        (op_id,),
    ).fetchone()
    if row is None:
        return None
    return checked_integer(row[0])


def archive(
    db: sqlite3.Connection,
    expected: Stamp,
    op_id: str,
    at: int,
) -> int:
    """Move one committed bundle and return its original transfer time on replay.

    Pass a writer-owned connection outside any transaction. Reopen and acquire a
    fresh stamp after an uncertain commit. Errors affect maintenance alone.
    """
    checked_integer(at)
    if db.in_transaction:
        message = "Commit terminal work before starting archival"
        raise ArchiveError(message)
    try:
        with transaction(db, expected):
            return _move(db, op_id, at)
    except (sqlite3.Error, StateError) as error:
        message = "Cannot archive operation; check state and retry maintenance only"
        raise ArchiveError(message) from error


def _move(db: sqlite3.Connection, op_id: str, at: int) -> int:
    """Reject conflicting evidence rather than replacing either copy."""
    previous = archived_at(db, op_id)
    if previous is None:
        _transfer(db, op_id, at)
        return at
    if db.execute("SELECT 1 FROM operation WHERE op_id = ?", (op_id,)).fetchone():
        message = "Operation exists in both live and historical state"
        raise StateError(message)
    return previous


def _transfer(db: sqlite3.Connection, op_id: str, at: int) -> None:
    """Check eligibility again and move the complete parent and child rows."""
    parent = db.execute(
        "INSERT INTO history_operation SELECT ?, o.* FROM operation o "
        "JOIN archive_candidates c USING (op_id) WHERE o.op_id = ?",
        (at, op_id),
    )
    if parent.rowcount != 1:
        message = "Operation is not eligible for archival"
        raise StateError(message)
    removals = [
        (remove, db.execute(copy, (op_id,)).rowcount)
        for copy, remove in TRANSFER_GROUPS
    ]
    for remove, count in reversed(removals):
        if db.execute(remove, (op_id,)).rowcount != count:
            message = "Archive transfer count mismatch"
            raise StateError(message)
    removed = db.execute("DELETE FROM operation WHERE op_id = ?", (op_id,))
    if removed.rowcount != 1:
        message = "Operation disappeared during archival"
        raise StateError(message)
