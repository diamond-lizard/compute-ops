#!/usr/bin/env python3
# Check the known-hosts inventory on disk against the manifest; imported, never run.
"""A declared pin gap is evidence to report; a gap on disk is a corrupt backup."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_manifest_types import MAX_ENTRIES
from compute_ops.core.state.backup_pins_source import read_digest, require_slot
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.managed_paths import open_existing, verify_file
from compute_ops.core.state.restore_source import listing

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest import BackupManifest
    from compute_ops.core.state.backup_manifest_records import PinRecord
    from compute_ops.core.state.restore_source import Source


def _verify(hosts: int, pin: PinRecord) -> None:
    with ExitStack() as stack:
        fd = open_existing(stack, hosts, pin.slot)
        seen = read_digest(fd)
        verify_file(hosts, pin.slot, fd)
    if seen != (pin.size, pin.digest):
        message = "Backup known-hosts bytes differ from the manifest"
        raise SnapshotMismatchError(message)


def verify_pins(source: Source, manifest: BackupManifest) -> tuple[PinRecord, ...]:
    """Require the files on disk to be exactly the manifest's declared pins.

    Non-canonical names, links, modes or mounts raise ``StateError``; missing,
    extra or altered files raise ``SnapshotMismatchError``. Manifest
    discrepancies are not consulted here: they never excuse a missing file.
    """
    names = listing(source.hosts, MAX_ENTRIES)
    for name in names:
        require_slot(name)
    if names != [pin.slot for pin in manifest.pins]:
        message = "Backup known-hosts names differ from the manifest inventory"
        raise SnapshotMismatchError(message)
    for pin in manifest.pins:
        _verify(source.hosts, pin)
    return tuple(manifest.pins)
