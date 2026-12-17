#!/usr/bin/env python3
# Copy the selected backup pins into a restore stage, then inventory the stage.
"""Bytes come only from the pinned backup and must equal the manifest exactly."""

import os
from contextlib import ExitStack
from hashlib import sha256
from typing import TYPE_CHECKING

from vast_engine.state.backup_pins_source import CHUNK
from vast_engine.state.backup_snapshot_evidence import SnapshotMismatchError
from vast_engine.state.managed_paths import open_existing, verify_directory, verify_file
from vast_engine.state.pin_paths import KNOWN_HOSTS
from vast_engine.state.publication_files import pin_inventory
from vast_engine.state.publication_tree import pin

if TYPE_CHECKING:
    from vast_engine.state.backup_manifest_records import PinRecord
    from vast_engine.state.publication_io import Publication
    from vast_engine.state.publication_seal import Pins
    from vast_engine.state.publication_stage import Stage
    from vast_engine.state.restore_source import Source


def _drain(fd: int, limit: int) -> bytes:
    """Read the file, but never more than one byte past ``limit``."""
    chunks: list[bytes] = []
    size = 0
    while size <= limit and (chunk := os.read(fd, min(CHUNK, limit + 1 - size))):
        chunks.append(chunk)
        size += len(chunk)
    return b"".join(chunks)


def _read(hosts: int, record: PinRecord) -> bytes:
    """Read one pinned backup file, never past its declared size, and match it."""
    with ExitStack() as stack:
        fd = open_existing(stack, hosts, record.slot)
        data = _drain(fd, record.size)
        verify_file(hosts, record.slot, fd)
    if len(data) != record.size or sha256(data).hexdigest() != record.digest:
        message = "Backup known-hosts bytes differ from the manifest"
        raise SnapshotMismatchError(message)
    return data


def copy_pins(
    job: Publication, stage: Stage, source: Source, preserved: tuple[PinRecord, ...]
) -> None:
    """Write each preserved pin into the stage's known-hosts as a new private file.

    The bytes are read through the pinned backup directory and checked against
    the manifest before they are written; the backup must still be the same
    directory afterwards. The stage must still be the reserved directory.
    """
    if not preserved:
        return
    backup = source.path / KNOWN_HOSTS
    verify_directory(backup, source.hosts)
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        folder = tree.child(stack, KNOWN_HOSTS)
        for record in preserved:
            job.write(folder.fd, record.slot, _read(source.hosts, record))
    verify_directory(backup, source.hosts)


def staged_pins(job: Publication, stage: Stage) -> Pins:
    """Reread the stage's known-hosts files: names, sizes and SHA-256 digests."""
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        return pin_inventory(tree)
