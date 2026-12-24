#!/usr/bin/env python3
# Upgrade state from version 1 by adding the record of seen instances.
"""Admit exactly the version 1 catalog, add only new objects and copy evidence."""

from typing import TYPE_CHECKING

from compute_ops.core.state.backup_snapshot_evidence import SnapshotEvidence, capture
from compute_ops.core.state.database import verify_integrity
from compute_ops.core.state.migration_atomic import MigrationStep
from compute_ops.core.state.publication_queries import SELECTS
from compute_ops.core.state.publication_seal import inventory
from compute_ops.core.state.report_evidence import accounts
from compute_ops.core.state.schema import (
    APPLICATION_ID,
    SIGHTING_STATEMENTS,
    V1_CATALOG,
    StateError,
)
from compute_ops.core.state.sighting_evidence import COPIES
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    import sqlite3

_CATALOG = "SELECT sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*'"
_ADDED_TABLES = frozenset({"instance_sighting", "history_instance_sighting"})


def read_v1(db: sqlite3.Connection) -> SnapshotEvidence:
    """Admit exactly a version 1 database and describe all its rows."""
    header = (
        db.execute("PRAGMA application_id").fetchone()[0],
        db.execute("PRAGMA user_version").fetchone()[0],
    )
    catalog = {row[0] for row in db.execute(_CATALOG)}
    if header != (APPLICATION_ID, 1) or catalog != V1_CATALOG:
        message = "Not an unmodified version 1 state; restore a compatible backup"
        raise StateError(message)
    current = stamp(db)
    verify_integrity(db)
    tables = tuple(
        (name, inventory(db.execute(sql)))
        for name, sql in SELECTS
        if name not in _ADDED_TABLES
    )
    return SnapshotEvidence(*header, current, accounts(db), tables)


def _add_sightings(db: sqlite3.Connection) -> None:
    """Create the new objects, then mark every instance already proven seen."""
    for statement in SIGHTING_STATEMENTS:
        db.execute(statement)
    for statement in COPIES:
        db.execute(statement)


SIGHTING_STEP = MigrationStep(1, 2, read_v1, _add_sightings, capture)
# Shown to the operator before they confirm the upgrade.
SIGHTING_CHANGES = (
    "Record which rented instances the provider has shown since they were created,"
    " filled in from existing evidence; an instance without such evidence counts"
    " as never seen"
)
