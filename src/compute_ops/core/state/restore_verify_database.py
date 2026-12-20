#!/usr/bin/env python3
# Open only the verified private copy and compare it with the manifest.
"""The manifest supplies every expectation; the copy is never its own witness."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_snapshot_evidence import (
    SnapshotMismatchError,
    capture,
)
from compute_ops.core.state.backup_snapshot_files import NAME, identity
from compute_ops.core.state.connections import connection
from compute_ops.core.state.managed_paths import verify_directory
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, atomic

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest import BackupManifest
    from compute_ops.core.state.backup_snapshot_evidence import SnapshotEvidence
    from compute_ops.core.state.restore_verify_workspace import Workspace


def require_same(manifest: BackupManifest, actual: SnapshotEvidence) -> None:
    """Require evidence read from a copy to equal the manifest's expectations."""
    if Stamp(manifest.installation_id, manifest.revision) != actual.stamp:
        message = "Backup database is stale or from another installation"
        raise SnapshotMismatchError(message)
    expected = (
        manifest.application_id,
        manifest.schema_version,
        manifest.bindings,
        [(table.name, table.digest) for table in manifest.tables],
    )
    seen = (
        actual.application_id,
        actual.schema_version,
        actual.bindings_digest,
        sorted(actual.table_digests),
    )
    if seen != expected:
        message = "Backup database differs from its manifest evidence"
        raise SnapshotMismatchError(message)


def verify_database(space: Workspace, manifest: BackupManifest) -> None:
    """Run integrity, foreign-key and evidence checks on the private copy only.

    Call after the header version check: this refuses any other schema with a
    generic error. SQLite may create companions; they live in the workspace.
    """
    verify_directory(space.path, space.fd)
    copy = identity(space.fd)
    try:
        with connection(space.path / NAME) as db, atomic(db, write=False):
            actual = capture(db)
    except sqlite3.Error as error:
        message = "Cannot read the private copy of the backup database"
        raise StateError(message) from error
    verify_directory(space.path, space.fd)
    if identity(space.fd) != copy:
        message = "Private database copy was replaced during verification"
        raise StateError(message)
    require_same(manifest, actual)
