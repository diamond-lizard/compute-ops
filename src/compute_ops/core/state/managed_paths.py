#!/usr/bin/env python3
# Validate private state paths for writer and installation scopes.
"""Pin directories and coordination files; leave all SQLite opens to SQLite."""

import os
import stat
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.mount_evidence import require_mount
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

_FLAGS: Final = os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY


def _private(info: os.stat_result, *, directory: bool) -> None:
    """Reject unsafe ownership, access, entry type or regular-file aliases."""
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        message = "Expected a private state directory or file owned by this user"
        raise StateError(message)
    if not directory and info.st_nlink != 1:
        message = "Refusing a multiply linked state file"
        raise StateError(message)


def entry(directory: int, name: str) -> os.stat_result:
    """Inspect a fixed child name without opening the file or following links."""
    return os.stat(name, dir_fd=directory, follow_symlinks=False)


def private_file(directory: int, name: str) -> os.stat_result:
    """Check an existing regular file by metadata alone, including SQLite files."""
    info = entry(directory, name)
    _private(info, directory=False)
    require_mount(directory, name, info.st_dev)
    return info


def verify_directory(path: Path, fd: int) -> None:
    """Reject renamed directories and replacements even at the same path."""
    current = path.stat(follow_symlinks=False)
    _private(current, directory=True)
    if not os.path.samestat(current, os.fstat(fd)):
        message = f"State directory changed during use: {path}"
        raise StateError(message)


def pin_directory(stack: ExitStack, path: Path, parent: int | None = None) -> int:
    """Open the root or a single managed child relative to its pinned parent."""
    name = path if parent is None else path.name
    if parent is not None:
        require_mount(parent, path.name, entry(parent, path.name).st_dev)
    flags = _FLAGS | os.O_DIRECTORY
    fd = stack.enter_context(descriptor(name, flags, directory=parent))
    verify_directory(path, fd)
    if parent is not None:
        require_mount(parent, path.name, os.fstat(fd).st_dev, pinned=fd)
    return fd


def verify_file(directory: int, name: str, fd: int) -> None:
    """Require the descriptor to refer to the current safe named entry."""
    current = entry(directory, name)
    _private(current, directory=False)
    require_mount(directory, name, current.st_dev, pinned=fd)
    if not os.path.samestat(current, os.fstat(fd)):
        message = f"State file changed during use: {name}"
        raise StateError(message)


def open_existing(stack: ExitStack, directory: int, name: str) -> int:
    """Open a validated coordination or pin file, never a database component."""
    private_file(directory, name)
    fd = stack.enter_context(descriptor(name, _FLAGS, directory=directory))
    verify_file(directory, name, fd)
    return fd


def create_lock(stack: ExitStack, directory: int, name: str) -> int:
    """Reserve a new coordination inode, refusing even a racing existing file."""
    flags = os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDWR | os.O_CREAT | os.O_EXCL
    return stack.enter_context(descriptor(name, flags, directory=directory))


def directory_identity(directory: int) -> tuple[int, int]:
    """Identify a pinned directory independently of spelling or aliases."""
    info = os.fstat(directory)
    return info.st_dev, info.st_ino
