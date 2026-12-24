#!/usr/bin/env python3
# Create and verify the private SQLite catalog for provisioning state.
"""Versioned SQL declarations and compatibility checks, independent of publication."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.account_schema import BINDING_SCHEMA, INSTALLATION_SCHEMA
from compute_ops.core.state.attempt_schema import ATTEMPT_SCHEMA
from compute_ops.core.state.deletion_schema import DELETION_SCHEMA
from compute_ops.core.state.history_eligibility import ELIGIBLE_OPERATIONS
from compute_ops.core.state.history_schema import history_schema
from compute_ops.core.state.pin_schema import PIN_SCHEMA
from compute_ops.core.state.recovery_schema import RECOVERY_SCHEMA
from compute_ops.core.state.rental_schema import RENTAL_SCHEMA
from compute_ops.core.state.resource_schema import RESOURCE_SCHEMA
from compute_ops.core.state.sighting_schema import SIGHTING_SCHEMA
from compute_ops.core.state.term_schema import TERM_SCHEMA

if TYPE_CHECKING:
    import sqlite3

APPLICATION_ID: Final = 0x434F5053
SCHEMA_VERSION: Final = 2
MAX_INTEGER: Final = (1 << 63) - 1

_OPERATIONAL: Final = (
    BINDING_SCHEMA,
    INSTALLATION_SCHEMA,
    *RENTAL_SCHEMA,
    *ATTEMPT_SCHEMA,
    *TERM_SCHEMA,
    *RESOURCE_SCHEMA,
    *SIGHTING_SCHEMA,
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
# What version 2 added, live and archived. The rest is the version 1 catalog.
SIGHTING_STATEMENTS: Final = tuple(s for s in _CATALOG if "instance_sighting" in s)
V1_CATALOG: Final = _EXPECTED.difference(SIGHTING_STATEMENTS)


class StateError(Exception):
    """State cannot be used safely for the requested operation."""


class OlderSchemaError(StateError):
    """The state has an older schema, which only an explicit migration changes."""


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
        raise OlderSchemaError(message)
    sql = "SELECT sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*'"
    rows = db.execute(sql)
    if {row[0] for row in rows} != _EXPECTED:
        message = "Unexpected database catalog; restore a compatible backup"
        raise StateError(message)
