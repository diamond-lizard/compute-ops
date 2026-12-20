#!/usr/bin/env python3
# Seal a verified backup stage with its independently checked file inventory.
"""Only an exact staged bundle may proceed to the no-replace publication step."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING, Final

from compute_ops.core.state import backup_snapshot_files as snapshot_files
from compute_ops.core.state.backup_manifest import BackupManifest
from compute_ops.core.state.backup_manifest_codec import (
    decode_manifest,
    encode_manifest,
)
from compute_ops.core.state.backup_manifest_records import TableEvidence
from compute_ops.core.state.backup_manifest_types import FORMAT_VERSION
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import open_existing, verify_file
from compute_ops.core.state.pin_paths import KNOWN_HOSTS
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest_records import Discrepancy, PinRecord
    from compute_ops.core.state.backup_snapshot import BackupSnapshot
    from compute_ops.core.state.backup_stage import StagedDirectory

MANIFEST_NAME: Final = "manifest.json"


def _database(stage: StagedDirectory, snapshot: BackupSnapshot) -> None:
    """Sync the closed file and verify the same bytes that passed SQLite checks."""
    snapshot_files.require_closed(stage.fd)
    inode = snapshot_files.identity(stage.fd)
    with ExitStack() as stack:
        fd = open_existing(stack, stage.fd, snapshot.name)
        stage.filesystem.sync_file(fd)
        verify_file(stage.fd, snapshot.name, fd)
    if snapshot_files.digest(stage.fd, inode) != (snapshot.size, snapshot.digest):
        message = "Verified backup database changed before publication"
        raise StateError(message)


def _write_manifest(stage: StagedDirectory, manifest: BackupManifest) -> None:
    data = encode_manifest(manifest)
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with descriptor(MANIFEST_NAME, flags, directory=stage.fd) as fd:
        with os.fdopen(fd, "r+b", closefd=False) as stream:
            stream.write(data)
            stream.flush()
            stage.filesystem.sync_file(fd)
            stream.seek(0)
            readback = stream.read(len(data) + 1)
        verify_file(stage.fd, MANIFEST_NAME, fd)
    if readback != data or decode_manifest(readback) != manifest:
        message = "Backup manifest changed before publication"
        raise StateError(message)


def seal_artifact(
    stage: StagedDirectory,
    snapshot: BackupSnapshot,
    pins: tuple[PinRecord, ...],
    discrepancies: tuple[Discrepancy, ...],
) -> BackupManifest:
    """Write and verify manifest v1 after the database and pins are complete."""
    stage.verify()
    _database(stage, snapshot)
    evidence = snapshot.evidence
    manifest = BackupManifest(
        format_version=FORMAT_VERSION,
        application_id=evidence.application_id,
        schema_version=evidence.schema_version,
        installation_id=evidence.stamp.installation_id,
        revision=evidence.stamp.revision,
        bindings=evidence.bindings_digest,
        tables=[
            TableEvidence(name=n, digest=d) for n, d in sorted(evidence.table_digests)
        ],
        database_size=snapshot.size,
        database_digest=snapshot.digest,
        pins=list(pins),
        discrepancies=list(discrepancies),
    )
    _write_manifest(stage, manifest)
    with os.scandir(stage.fd) as entries:
        names = {entry.name for entry in entries}
    if names != {MANIFEST_NAME, snapshot.name, KNOWN_HOSTS}:
        message = "Unexpected entries in the staged backup"
        raise StateError(message)
    return manifest
