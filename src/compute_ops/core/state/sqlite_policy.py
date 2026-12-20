#!/usr/bin/env python3
# Apply and verify WAL and transaction safety before handing out a connection.
"""Do not fall back to weaker durability when a filesystem refuses WAL."""

import sqlite3
import sys

from compute_ops.core.state.schema import StateError


def configure(db: sqlite3.Connection, *, create: bool, writable: bool) -> None:
    """Require connection-local safety settings before any transaction."""
    if not writable:
        _restrict_reader(db)
    db.execute("PRAGMA foreign_keys = ON")
    if db.execute("PRAGMA foreign_keys").fetchone() != (1,):
        message = "SQLite foreign keys unavailable; use a supported SQLite build"
        raise StateError(message)
    pragma = "PRAGMA journal_mode = WAL" if create else "PRAGMA journal_mode"
    if db.execute(pragma).fetchone() != ("wal",):
        message = "WAL required; check local filesystem support and restore valid state"
        raise StateError(message)
    if writable:
        _durability(db)
    # The WAL startup allowance must never extend into a transaction or checkpoint.
    db.execute("PRAGMA busy_timeout = 0")


def _restrict_reader(db: sqlite3.Connection) -> None:
    option = sqlite3.SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE
    try:
        db.setconfig(option)
        suppressed = db.getconfig(option)
    except sqlite3.Error as error:
        message = "SQLite rejected reader checkpoint protection; check the Python build"
        raise StateError(message) from error
    if not suppressed:
        message = "SQLite cannot suppress reader checkpoints; check the Python build"
        raise StateError(message)
    db.execute("PRAGMA query_only = ON")
    if db.execute("PRAGMA query_only").fetchone() != (1,):
        message = "SQLite query-only mode unavailable; check the Python build"
        raise StateError(message)
    db.set_authorizer(authorize_reader)


def authorize_reader(
    action: int,
    name: str | None,
    argument: str | None,
    _database: str | None,
    _source: str | None,
) -> int:
    """Do not let a read-only connection checkpoint, leave WAL or attach a writer."""
    if action == sqlite3.SQLITE_ATTACH:
        return sqlite3.SQLITE_DENY
    if action != sqlite3.SQLITE_PRAGMA or not name:
        return sqlite3.SQLITE_OK
    pragma = name.casefold()
    leaves_wal = pragma == "journal_mode" and argument is not None
    if pragma == "wal_checkpoint" or leaves_wal:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _durability(db: sqlite3.Connection) -> None:
    if sys.platform == "darwin":
        _full_sync(db)
    db.execute("PRAGMA recursive_triggers = ON")
    db.execute("PRAGMA synchronous = FULL")
    if db.execute("PRAGMA recursive_triggers").fetchone() != (1,):
        message = "SQLite trigger protection unavailable; check the SQLite build"
        raise StateError(message)
    if db.execute("PRAGMA synchronous").fetchone() != (2,):
        message = "SQLite FULL synchronization required; check the SQLite build"
        raise StateError(message)


def _full_sync(db: sqlite3.Connection) -> None:
    db.execute("PRAGMA fullfsync = ON")
    db.execute("PRAGMA checkpoint_fullfsync = ON")
    if db.execute("PRAGMA fullfsync").fetchone() != (1,):
        message = "SQLite full filesystem synchronization is unavailable"
        raise StateError(message)
    if db.execute("PRAGMA checkpoint_fullfsync").fetchone() != (1,):
        message = "SQLite full checkpoint synchronization is unavailable"
        raise StateError(message)
