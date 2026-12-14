#!/usr/bin/env python3
# Carry the guarded installation identity from open into each SQL transaction.
"""A readable SQLite catalog is not proof that this is the selected installation."""

import sqlite3
import stat
from pathlib import Path

from vast_engine.state.schema import StateError


class StateConnection(sqlite3.Connection):
    """Bind the immutable expected ID to one scoped SQLite connection."""

    installation_id: str | None = None


def require_private_file(path: Path) -> None:
    """Reject aliases before an unguarded private open can disturb SQLite locks."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if info.st_nlink != 1 or not stat.S_ISREG(info.st_mode):
        message = f"Expected a private database file, not an alias: {path}"
        raise StateError(message)


def require_staging(db: sqlite3.Connection) -> None:
    """Never rewrite the identity of a published installation in place."""
    if isinstance(db, StateConnection) and db.installation_id is not None:
        message = "Restoration requires private staging, not active state"
        raise StateError(message)


def verify_identity(db: sqlite3.Connection, actual: str, primary: str) -> None:
    """Match the marker and the required first provider within this snapshot."""
    if not isinstance(db, StateConnection) or db.installation_id is None:
        return
    if actual != db.installation_id:
        message = "Database differs from the active installation marker; restore state"
        raise StateError(message)
    if primary != "vast":
        message = "Missing primary Vast binding; restore verified state"
        raise StateError(message)
