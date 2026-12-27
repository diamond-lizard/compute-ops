#!/usr/bin/env python3
# Imported by the checks of a failed destruction: read one saved row.
"""Read only; say in words why a row, or an operation row, cannot be used."""

import sqlite3
from typing import TYPE_CHECKING, Final

from compute_ops.core.sqlite_failures import system_failure
from compute_ops.core.state.operation_state import rental_work
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from compute_ops.core.state.deletions import Deletion

_OPERATION: Final = (
    "SELECT provider, origin_installation, disposition, ended_at "
    "FROM operation WHERE op_id = ?"
)


def read_rows(db: sqlite3.Connection, query: str, key: str) -> list[sqlite3.Row] | str:
    """Return the rows, at least one, or say why there are none to read.

    Only a stored value which cannot be decoded is unreadable; other failures
    propagate.
    """
    try:
        rows = db.execute(query, (key,)).fetchall()
    except sqlite3.OperationalError as error:
        if system_failure(error):
            raise
        return "cannot be read"
    return rows or "is missing"


def read_row(db: sqlite3.Connection, query: str, key: str) -> sqlite3.Row | str:
    """Return the first row, or say why there is none to read."""
    rows = read_rows(db, query, key)
    return rows if isinstance(rows, str) else rows[0]


def operation(
    db: sqlite3.Connection, op_id: str, provider: str, name: str
) -> str | sqlite3.Row:
    """Return the operation of this installation and provider, or what is wrong."""
    row = read_row(db, _OPERATION, op_id)
    if isinstance(row, str):
        return f"The saved record of {name} {row}"
    if (row[0], row[1]) != (provider, stamp(db).installation_id):
        return f"The saved record of {name} does not fit it"
    return row


def pending_operation(
    db: sqlite3.Connection, intent: Deletion, target: str
) -> str | None:
    """Check the operation which a pending delete cannot be continued without."""
    name = f"the operation of the pending delete of {target}"
    row = operation(db, intent.op_id, intent.identity.provider, name)
    if isinstance(row, str):
        return row
    running = row[2] in ("open", "unresolved") and row[3] is None
    if not running and not rental_work(db, intent.op_id):
        return f"The saved record of {name} does not fit it"
    return None
