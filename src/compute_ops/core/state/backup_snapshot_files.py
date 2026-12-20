#!/usr/bin/env python3
# Inspect the staged snapshot file and its SQLite companions by descriptor.
"""Digest only after every SQLite handle has closed; never delete a companion."""

import hashlib
import os
from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import (
    entry,
    open_existing,
    private_file,
    verify_directory,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

NAME: Final = "snapshot.sqlite3"
_COMPANIONS: Final = ("-wal", "-shm", "-journal")
_FLAGS: Final = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK


@contextmanager
def pinned_parent(path: Path) -> Iterator[int]:
    """Pin the private stage directory that will hold the snapshot."""
    if path.name != NAME:
        message = f"Backup snapshot must be named {NAME}"
        raise StateError(message)
    with ExitStack() as stack:
        try:
            fd = stack.enter_context(descriptor(path.parent, _FLAGS))
        except OSError as error:
            message = f"Cannot use backup stage {path.parent}"
            raise StateError(message) from error
        verify_directory(path.parent, fd)
        yield fd
        verify_directory(path.parent, fd)


def require_fresh(directory: int) -> None:
    """Refuse an existing database or companion; SQLite could adopt its frames."""
    for suffix in ("", *_COMPANIONS):
        try:
            entry(directory, NAME + suffix)
        except FileNotFoundError:
            continue
        message = f"Backup stage already holds {NAME + suffix}; kept untouched"
        raise StateError(message)


def require_closed(directory: int) -> None:
    """Require SQLite to have removed its companions; keep any that remain."""
    for suffix in _COMPANIONS:
        try:
            entry(directory, NAME + suffix)
        except FileNotFoundError:
            continue
        message = f"SQLite companion {NAME + suffix} remains; kept for inspection"
        raise StateError(message)


def identity(directory: int) -> tuple[int, int]:
    """Identify the private, singly linked snapshot inode."""
    info = private_file(directory, NAME)
    return info.st_dev, info.st_ino


def digest(directory: int, expected: tuple[int, int]) -> tuple[int, str]:
    """Hash the closed file, requiring the same inode and a stable size."""
    with ExitStack() as stack:
        fd = open_existing(stack, directory, NAME)
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) != expected:
            message = "Backup snapshot file was replaced during verification"
            raise StateError(message)
        hasher = hashlib.sha256()
        size = 0
        while chunk := os.read(fd, 1 << 20):
            hasher.update(chunk)
            size += len(chunk)
        if os.fstat(fd).st_size != size:
            message = "Backup snapshot file changed during verification"
            raise StateError(message)
        return size, hasher.hexdigest()
