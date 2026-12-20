#!/usr/bin/env python3
# Preview and back up a state whose schema the migration caller has admitted.
"""Migration-only entry points; ordinary backups still accept the current schema.

The caller supplies a trusted evidence reader for exactly one source schema. It
runs in an open read transaction on the live source and on the independently
reopened copy, and must admit the exact catalog, application id and version and
validate integrity and bindings. The manifest, pin copies and pin queries keep
their current formats, so an admitted schema must retain every table and column
that provenance capture reads; the backup refuses it otherwise.
"""

from typing import TYPE_CHECKING

from compute_ops.core.state.backup import backup_locked
from compute_ops.core.state.backup_media import BackupMedia
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.migration_source_scope import (
    MigrationSnapshot,
    migration_snapshot,
)
from compute_ops.core.state.migration_source_types import MigrationRequest

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.backup import BackupResult
    from compute_ops.core.state.backup_snapshot_evidence import (
        SchemaEvidence,
        SnapshotEvidence,
    )
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_files import Reader

__all__ = [
    "MigrationRequest",
    "MigrationSnapshot",
    "backup_source",
    "backup_source_locked",
    "migration_snapshot",
    "preview_source",
]


def preview_source(root: Path, read: SchemaEvidence) -> SnapshotEvidence:
    """Read the admitted source evidence; creates and writes nothing."""
    with installation(root) as tree, migration_snapshot(tree, read) as view:
        return view.evidence


def backup_source_locked(
    owner: WriterLock, reader: Reader, media: BackupMedia, request: MigrationRequest
) -> BackupResult:
    """Back up under the caller's idle writer lock; refuse unless it matches."""
    return backup_locked(owner, reader, media, request)


def backup_source(
    root: Path,
    reader: Reader,
    request: MigrationRequest,
    *,
    media: BackupMedia | None = None,
) -> BackupResult:
    """Take the writer lock and back up the admitted source under the root."""
    with writer(root) as owner:
        return backup_source_locked(owner, reader, media or BackupMedia(), request)
