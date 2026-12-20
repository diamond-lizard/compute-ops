#!/usr/bin/env python3
# Keep private, digest-checked copies of the selected backup pins.
"""Bytes come only from the pinned backup and must equal the manifest exactly."""

import os
from contextlib import ExitStack
from hashlib import sha256
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.backup_pins_source import CHUNK
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import (
    open_existing,
    verify_directory,
    verify_file,
)
from compute_ops.core.state.pin_paths import KNOWN_HOSTS
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.backup_manifest_records import PinRecord
    from compute_ops.core.state.restore_source import Source
    from compute_ops.core.state.restore_verify_workspace import Workspace

PRIVATE: Final = "pin-"
CHANGED: Final = "Private known-hosts copy differs from the verified bytes"
_CREATE: Final = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_NONBLOCK
_BACKUP: Final = "Backup known-hosts bytes differ from the manifest"


def private_path(space: Workspace, slot: str) -> Path:
    """Spell a private pin copy; the name cannot collide with the database copy."""
    return space.path / (PRIVATE + slot)


def _drain(fd: int, limit: int) -> bytes:
    """Read the file, but never more than one byte past ``limit``."""
    chunks: list[bytes] = []
    size = 0
    while size <= limit and (chunk := os.read(fd, min(CHUNK, limit + 1 - size))):
        chunks.append(chunk)
        size += len(chunk)
    return b"".join(chunks)


def read_checked(directory: int, name: str, record: PinRecord, failure: str) -> bytes:
    """Read one pinned file, never past its declared size, and match it."""
    with ExitStack() as stack:
        fd = open_existing(stack, directory, name)
        data = _drain(fd, record.size)
        verify_file(directory, name, fd)
    if len(data) != record.size or sha256(data).hexdigest() != record.digest:
        raise SnapshotMismatchError(failure)
    return data


def _write_private(space: Workspace, record: PinRecord, data: bytes) -> None:
    """Write a new 0600 private copy, owned by the verification workspace."""
    name = PRIVATE + record.slot
    with ExitStack() as stack:
        fd = stack.enter_context(descriptor(name, _CREATE, directory=space.fd))
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb", closefd=False) as target:
            target.write(data)
        verify_file(space.fd, name, fd)


def copy_private(
    source: Source, space: Workspace, preserved: tuple[PinRecord, ...]
) -> None:
    """Copy each preserved pin from the pinned backup into the private workspace.

    Every byte is checked against the manifest before it is kept, and the
    backup must still be the same directory afterwards.
    """
    if not preserved:
        return
    backup = source.path / KNOWN_HOSTS
    verify_directory(backup, source.hosts)
    for record in preserved:
        data = read_checked(source.hosts, record.slot, record, _BACKUP)
        _write_private(space, record, data)
    verify_directory(backup, source.hosts)


def require_private(space: Workspace, preserved: tuple[PinRecord, ...]) -> None:
    """Require the private copies to still be exactly the verified bytes."""
    verify_directory(space.path, space.fd)
    for record in preserved:
        read_checked(space.fd, PRIVATE + record.slot, record, CHANGED)
    with os.scandir(space.fd) as entries:
        names = {e.name for e in entries if e.name.startswith(PRIVATE)}
    if names != {PRIVATE + record.slot for record in preserved}:
        message = "Private known-hosts copies differ from the preserved pin set"
        raise StateError(message)
