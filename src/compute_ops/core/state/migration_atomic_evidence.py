#!/usr/bin/env python3
# Read and compare the evidence that brackets one migration step.
"""Every refusal happens inside the step's transaction, so it rolls back."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_snapshot_evidence import (
    SnapshotMismatchError,
)
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp

if TYPE_CHECKING:
    from compute_ops.core.state.backup_snapshot_evidence import (
        SchemaEvidence,
        SnapshotEvidence,
    )


def header(db: sqlite3.Connection) -> tuple[int, int]:
    """Read the application id and schema version straight from the database."""
    return (
        db.execute("PRAGMA application_id").fetchone()[0],
        db.execute("PRAGMA user_version").fetchone()[0],
    )


def read(reader: SchemaEvidence, db: sqlite3.Connection) -> SnapshotEvidence:
    """Run a trusted evidence reader; its refusals stay its own errors."""
    try:
        evidence = reader(db)
    except sqlite3.Error as error:
        message = "Cannot read migration evidence; check integrity and restore"
        raise StateError(message) from error
    return evidence


def require_source(
    db: sqlite3.Connection,
    reader: SchemaEvidence,
    preview: SnapshotEvidence,
    version: int,
) -> None:
    """Refuse a step that does not start exactly at the confirmed preview."""
    if header(db) != (preview.application_id, version):
        message = "Migration step does not start at the previewed schema version"
        raise StateError(message)
    if read(reader, db) != preview:
        message = "Migration preview is stale or from another installation"
        raise SnapshotMismatchError(message)


def require_target(
    db: sqlite3.Connection,
    target: SnapshotEvidence,
    preview: SnapshotEvidence,
    version: int,
) -> None:
    """Refuse a result that moved identity or bindings, or skipped the bump."""
    expected = (preview.application_id, version)
    revised = Stamp(preview.stamp.installation_id, preview.stamp.revision + 1)
    if (
        header(db) != expected
        or (target.application_id, target.schema_version) != expected
        or target.stamp != revised
        or target.bindings != preview.bindings
    ):
        message = "Migrated state changed its identity, bindings or revision"
        raise StateError(message)
