#!/usr/bin/env python3
# Scope a snapshot or a single local mutation; never perform remote work inside.
"""Reject stale writer decisions and advance the installation revision once."""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.database_identity import verify_identity
from compute_ops.core.state.schema import MAX_INTEGER, StateError, verify_schema

if TYPE_CHECKING:
    from collections.abc import Iterator


@dataclass(frozen=True, slots=True)
class Stamp:
    """Identify one revision of one installation, not just a counter."""

    installation_id: str
    revision: int


def stamp(db: sqlite3.Connection) -> Stamp:
    """Read the installation in the current transaction, requiring a bound account."""
    row = db.execute(
        "SELECT i.installation_id, i.revision, i.primary_provider "
        "FROM installation AS i "
        "JOIN binding AS b ON i.primary_provider = b.provider "
        "WHERE i.singleton = 1 AND b.account_id <> ''",
    ).fetchone()
    if row is None:
        message = "Missing installation or primary account binding; restore state"
        raise StateError(message)
    verify_identity(db, row[0], row[2])
    return Stamp(row[0], row[1])


def advance_revision(db: sqlite3.Connection, expected: Stamp) -> None:
    """Advance exactly the stamped revision once; internal to the state package."""
    if expected.revision == MAX_INTEGER:
        message = "Installation revision exhausted; a new installation is required"
        raise StateError(message)
    updated = db.execute(
        "UPDATE installation SET revision = revision + 1 "
        "WHERE installation_id = ? AND revision = ?",
        (expected.installation_id, expected.revision),
    )
    if updated.rowcount != 1:
        message = "Installation changed during the transaction; refresh state"
        raise StateError(message)


@contextmanager
def atomic(db: sqlite3.Connection, *, write: bool) -> Iterator[None]:
    """Roll back interrupted work, including failed deferred checks at commit."""
    try:
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield
        db.execute("COMMIT")
    except sqlite3.OperationalError as error:
        # Python's own decoding errors carry no SQLite code.
        code = getattr(error, "sqlite_errorcode", 0)
        if not write or code & 0xFF != sqlite3.SQLITE_READONLY:
            raise
        message = (
            "The state database or its -wal or -shm file is not writable; this "
            "change was not saved; restore owner write access and retry"
        )
        raise StateError(message) from error
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")


def inspect_state(db: sqlite3.Connection) -> Stamp:
    """Check the catalog and binding inside the current snapshot."""
    try:
        verify_schema(db)
        return stamp(db)
    except sqlite3.DatabaseError as error:
        message = "Cannot inspect state; check locks, WAL access and integrity"
        raise StateError(message) from error


@contextmanager
def transaction(db: sqlite3.Connection, expected: Stamp) -> Iterator[None]:
    """Write against an observed stamp, leaving idempotent retries unchanged."""
    with atomic(db, write=True):
        if inspect_state(db) != expected:
            message = "Stale installation or revision; refresh state and consent"
            raise StateError(message)
        before = db.total_changes
        yield
        if db.total_changes != before:
            advance_revision(db, expected)
