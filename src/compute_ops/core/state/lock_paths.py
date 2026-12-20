#!/usr/bin/env python3
# Pin a private state directory and open its permanent writer lock safely.
"""Check named entries before opening and verify the locked inode afterwards."""

import errno
import fcntl
from typing import TYPE_CHECKING

from compute_ops.core.state.layout_entries import GUARD, WRITER, entries
from compute_ops.core.state.managed_paths import (
    create_lock,
    open_existing,
    pin_directory,
    verify_directory,
    verify_file,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path


def _open_writer(
    stack: ExitStack,
    root: Path,
    *,
    create: bool,
) -> tuple[int, int]:
    """Pin the root and open an independent description, never truncating W."""
    directory = pin_directory(stack, root)
    try:
        fd = open_existing(stack, directory, WRITER)
    except FileNotFoundError as error:
        if not create:
            message = f"Missing writer.lock in {root}; inspect state"
            raise StateError(message) from error
        entries(directory).require_coordination(directory)
        try:
            fd = create_lock(stack, directory, WRITER)
        except FileExistsError:
            fd = open_existing(stack, directory, WRITER)
    return directory, fd


def acquire_writer(
    stack: ExitStack, root: Path, *, create: bool
) -> tuple[int, int] | None:
    """Pin and lock W, returning no descriptors only on actual contention."""
    directory, fd = _open_writer(stack, root, create=create)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        if error.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
            raise
        return None
    verify_writer(root, directory, fd)
    if create:
        entries(directory).require_coordination(directory)
    return directory, fd


def verify_writer(root: Path, directory: int, fd: int) -> None:
    """Require both the pinned root and the writer inode at their original names."""
    verify_directory(root, directory)
    verify_file(directory, WRITER, fd)


def _guard_file(stack: ExitStack, directory: int, *, prepare: bool) -> int:
    """Only a writer preparing first publication may establish the guard."""
    if prepare:
        found = entries(directory)
        found.require_coordination(directory)
        if GUARD not in found.names:
            return create_lock(stack, directory, GUARD)
    return open_existing(stack, directory, GUARD)


def lock_guard(
    stack: ExitStack, directory: int, *, exclusive: bool, prepare: bool
) -> int:
    """Take the requested mode and check that the named inode is still locked."""
    fd = _guard_file(stack, directory, prepare=prepare)
    fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
    verify_file(directory, GUARD, fd)
    return fd
