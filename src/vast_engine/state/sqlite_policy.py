#!/usr/bin/env python3
# Apply and verify WAL and transaction safety before handing out a connection.
"""Do not fall back to weaker durability when a filesystem refuses WAL."""

import sqlite3

from vast_engine.state.schema import StateError


def configure(db: sqlite3.Connection, *, create: bool, writable: bool) -> None:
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
