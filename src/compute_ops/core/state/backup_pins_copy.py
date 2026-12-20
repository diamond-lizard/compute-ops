#!/usr/bin/env python3
# Copy known-hosts files into a private staged directory, one exclusive file each.
"""Create 0600 files without replacing anything, then sync them and the directory."""

import hashlib
import os
from contextlib import ExitStack
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.backup_pins_source import CHUNK
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import (
    open_existing,
    pin_directory,
    verify_file,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest_records import PinRecord
    from compute_ops.core.state.backup_stage import StagedDirectory
    from compute_ops.core.state.pin_paths import Hosts

DIRECTORY: Final = "known-hosts"
_CREATE: Final = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW


def _put(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view) :]


def _stamp(fd: int) -> tuple[int, int, int, int, int]:
    info = os.fstat(fd)
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _copy(hosts: Hosts, staged: StagedDirectory, into: int, pin: PinRecord) -> None:
    """Stream one source file to a new file; the source must not move meanwhile."""
    with ExitStack() as stack:
        source = open_existing(stack, hosts.fd, pin.slot)
        before = _stamp(source)
        target = stack.enter_context(descriptor(pin.slot, _CREATE, directory=into))
        os.fchmod(target, 0o600)
        hasher = hashlib.sha256()
        size = 0
        while chunk := os.read(source, CHUNK):
            hasher.update(chunk)
            size += len(chunk)
            _put(target, chunk)
        staged.filesystem.sync_file(target)
        verify_file(hosts.fd, pin.slot, source)
        seen = (size, hasher.hexdigest())
        if _stamp(source) != before or seen != (pin.size, pin.digest):
            message = "Known-hosts file changed during backup capture"
            raise StateError(message)


def copy_files(
    hosts: Hosts, staged: StagedDirectory, pins: tuple[PinRecord, ...]
) -> None:
    """Create ``known-hosts`` in the open stage and copy every pin file into it.

    The source digest was taken before the copy; a source that differs while
    being copied raises ``StateError``. Nothing is deleted on failure: the
    partial directory stays private in the stage for its owner to discard.
    """
    staged.verify()
    try:
        os.mkdir(DIRECTORY, 0o700, dir_fd=staged.fd)
    except FileExistsError as error:
        message = f"Backup stage already holds {DIRECTORY}; kept untouched"
        raise StateError(message) from error
    with ExitStack() as stack:
        into = pin_directory(stack, staged.path / DIRECTORY, staged.fd)
        os.fchmod(into, 0o700)
        staged.filesystem.require_mount(into, staged.mount)
        for pin in pins:
            _copy(hosts, staged, into, pin)
        staged.filesystem.sync_directory(into)
