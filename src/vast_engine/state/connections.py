#!/usr/bin/env python3
# Open scoped SQLite handles under the caller's installation guard.
"""Use WAL without fallback and require ownership for writable connections."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Final, Protocol

from vast_engine.state.schema import StateError

_MINIMUM_SQLITE: Final = (3, 37, 0)
# Concurrent first opens can contend while SQLite rebuilds its shared WAL index.
_WAL_OPEN_SECONDS: Final = 0.25


class Writer(Protocol):
    """Evidence of the outer writer lock, owned through connection close."""

    def require_writer(self, path: Path) -> None:
        """Raise if this owner does not hold write authority for this database."""
        ...


def _configure(db: sqlite3.Connection, *, create: bool, writable: bool) -> None:
    """Require connection-local safety settings before any transaction."""
    db.execute("PRAGMA foreign_keys = ON")
    if db.execute("PRAGMA foreign_keys").fetchone() != (1,):
        message = "SQLite foreign keys unavailable; use a supported SQLite build"
        raise StateError(message)
    pragma = "PRAGMA journal_mode = WAL" if create else "PRAGMA journal_mode"
    if db.execute(pragma).fetchone() != ("wal",):
        message = "WAL required; check local filesystem support and restore valid state"
        raise StateError(message)
    if writable:
        db.execute("PRAGMA recursive_triggers = ON")
        db.execute("PRAGMA synchronous = FULL")
        if db.execute("PRAGMA recursive_triggers").fetchone() != (1,):
            message = "SQLite trigger protection unavailable; check the SQLite build"
            raise StateError(message)
        if db.execute("PRAGMA synchronous").fetchone() != (2,):
            message = "SQLite FULL synchronization required; check the SQLite build"
            raise StateError(message)


def _open(path: Path, mode: str) -> sqlite3.Connection:
    """Escape the entire filename before adding a non-creating URI mode."""
    uri = f"{path.absolute().as_uri()}?mode={mode}"
    try:
        return sqlite3.connect(
            uri,
            uri=True,
            autocommit=True,
            timeout=_WAL_OPEN_SECONDS,
        )
    except sqlite3.Error as error:
        message = f"Cannot open {path}; check access or restore the missing database"
        raise StateError(message) from error


@contextmanager
def connection(
    path: Path,
    owner: Writer | None = None,
    *,
    create: bool = False,
) -> Iterator[sqlite3.Connection]:
    """Open existing state, or exclusively reserve a new private staging file."""
    if sqlite3.sqlite_version_info < _MINIMUM_SQLITE:
        message = "Use SQLite 3.37 or later for strict state tables"
        raise StateError(message)
    if owner is not None:
        owner.require_writer(path)
    if create:
        if owner is None:
            message = "Cannot initialize state without writer ownership"
            raise StateError(message)
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    mode = "ro" if owner is None else "rw"
    with closing(_open(path, mode)) as db:
        try:
            _configure(db, create=create, writable=owner is not None)
            # Never carry the startup allowance into a transaction or checkpoint.
            db.execute("PRAGMA busy_timeout = 0")
        except sqlite3.Error as error:
            message = f"Cannot configure {path}; check WAL access, locks and integrity"
            raise StateError(message) from error
        yield db
