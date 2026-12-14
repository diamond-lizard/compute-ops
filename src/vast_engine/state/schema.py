#!/usr/bin/env python3
# Create and verify the private SQLite catalog for provisioning state.
"""Versioned SQL declarations and compatibility checks, independent of publication."""

import sqlite3
from typing import Final

from vast_engine.state.attempt_schema import ATTEMPT_SCHEMA
from vast_engine.state.deletion_schema import DELETION_SCHEMA
from vast_engine.state.history_eligibility import ELIGIBLE_OPERATIONS
from vast_engine.state.history_schema import history_schema
from vast_engine.state.pin_schema import PIN_SCHEMA
from vast_engine.state.recovery_schema import RECOVERY_SCHEMA
from vast_engine.state.rental_schema import RENTAL_SCHEMA
from vast_engine.state.resource_schema import RESOURCE_SCHEMA
from vast_engine.state.term_schema import TERM_SCHEMA

APPLICATION_ID: Final = 0x434F5053
SCHEMA_VERSION: Final = 1
MAX_INTEGER: Final = (1 << 63) - 1

_BINDING: Final = """CREATE TABLE binding (
    provider TEXT NOT NULL PRIMARY KEY
        CHECK (provider <> '' AND instr(provider, ':') = 0),
    account_id TEXT NOT NULL CHECK (account_id <> ''),
    verified_at INTEGER NOT NULL CHECK (verified_at >= 0),
    UNIQUE (provider, account_id)
) STRICT"""

_INSTALLATION: Final = """CREATE TABLE installation (
    singleton INTEGER NOT NULL PRIMARY KEY CHECK (singleton = 1),
    installation_id TEXT NOT NULL UNIQUE CHECK (
        length(CAST(installation_id AS BLOB)) = 32
        AND length(installation_id) = 32 AND installation_id NOT GLOB '*[^0-9a-f]*'
        AND substr(installation_id, 13, 1) = '4'
        AND substr(installation_id, 17, 1) IN ('8', '9', 'a', 'b')
    ),
    revision INTEGER NOT NULL CHECK (revision > 0),
    primary_provider TEXT NOT NULL REFERENCES binding(provider)
) STRICT"""

_OPERATIONAL: Final = (
    _BINDING,
    _INSTALLATION,
    *RENTAL_SCHEMA,
    *ATTEMPT_SCHEMA,
    *TERM_SCHEMA,
    *RESOURCE_SCHEMA,
    *PIN_SCHEMA,
    *DELETION_SCHEMA,
    *RECOVERY_SCHEMA,
    ELIGIBLE_OPERATIONS,
    """CREATE TRIGGER immutable_binding BEFORE UPDATE ON binding
    BEGIN SELECT RAISE(ABORT, 'cannot change account binding'); END""",
    """CREATE TRIGGER retain_binding BEFORE DELETE ON binding
    BEGIN SELECT RAISE(ABORT, 'cannot remove account binding'); END""",
    """CREATE TRIGGER retain_primary BEFORE UPDATE OF primary_provider ON installation
    BEGIN SELECT RAISE(ABORT, 'cannot change primary provider'); END""",
    """CREATE TRIGGER retain_installation BEFORE DELETE ON installation
    BEGIN SELECT RAISE(ABORT, 'cannot remove installation'); END""",
)

_CATALOG: Final = (*_OPERATIONAL, *history_schema(_OPERATIONAL))
_EXPECTED: Final = frozenset(_CATALOG)
TABLES: Final = tuple(s.split()[2] for s in _CATALOG if s.startswith("CREATE TABLE "))


class StateError(Exception):
    """State cannot be used safely for the requested operation."""


def create_schema(db: sqlite3.Connection) -> None:
    """Install the catalog inside the caller's initialization transaction."""
    db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
    db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    for statement in _CATALOG:
        db.execute(statement)


def verify_schema(db: sqlite3.Connection) -> None:
    """Require the exact supported catalog; never repair tables during open."""
    if db.execute("PRAGMA application_id").fetchone() != (APPLICATION_ID,):
        message = "Not a provisioning database; check the selected path or restore"
        raise StateError(message)
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        message = f"Newer state schema {version} > {SCHEMA_VERSION}; use newer software"
        raise StateError(message)
    if version < SCHEMA_VERSION:
        message = (
            f"Older state schema {version} < {SCHEMA_VERSION}; "
            "run compute-ops migrate-state with the same config"
        )
        raise StateError(message)
    sql = "SELECT sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*'"
    rows = db.execute(sql)
    if {row[0] for row in rows} != _EXPECTED:
        message = "Unexpected database catalog; restore a compatible backup"
        raise StateError(message)
