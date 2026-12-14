#!/usr/bin/env python3
# Pin a private state directory and open its permanent writer lock safely.
"""Check named entries before opening and verify the locked inode afterwards."""

import fcntl
from contextlib import ExitStack
from pathlib import Path
from typing import Final

from vast_engine.state.managed_paths import (
    create_lock,
    entry,
    open_existing,
    pin_directory,
    private_file,
    verify_directory,
    verify_file,
)
from vast_engine.state.schema import StateError

_WRITER: Final = "writer.lock"
GUARD: Final = "installation.lock"


def _require_new_root(directory: int) -> None:
    """Never recreate a missing lock over active state or an existing guard."""
    for name in ("active", GUARD):
        try:
            entry(directory, name)
        except FileNotFoundError:
            continue
        try:
            private_file(directory, _WRITER)
        except FileNotFoundError as error:
            message = "Missing writer.lock; inspect managed state"
            raise StateError(message) from error


def open_writer(
    stack: ExitStack,
    root: Path,
    *,
    create: bool,
) -> tuple[int, int]:
    """Pin the root and open an independent description, never truncating W."""
    directory = pin_directory(stack, root)
    try:
        fd = open_existing(stack, directory, _WRITER)
    except FileNotFoundError as error:
        if not create:
            message = f"Missing writer.lock in {root}; inspect state"
            raise StateError(message) from error
        _require_new_root(directory)
        try:
            fd = create_lock(stack, directory, _WRITER)
        except FileExistsError:
            fd = open_existing(stack, directory, _WRITER)
    return directory, fd


def verify_writer(root: Path, directory: int, fd: int) -> None:
    """Require both the pinned root and the writer inode at their original names."""
    verify_directory(root, directory)
    verify_file(directory, _WRITER, fd)


def _guard_file(stack: ExitStack, directory: int, *, prepare: bool) -> int:
    """Only a writer preparing first publication may establish the guard."""
    if prepare:
        try:
            entry(directory, "active")
        except FileNotFoundError:
            return _first_guard(stack, directory)
    return open_existing(stack, directory, GUARD)


def _first_guard(stack: ExitStack, directory: int) -> int:
    """Reuse an existing first-use guard after interrupted preparation."""
    try:
        return create_lock(stack, directory, GUARD)
    except FileExistsError:
        return open_existing(stack, directory, GUARD)


def lock_guard(
    stack: ExitStack, directory: int, *, exclusive: bool, prepare: bool
) -> int:
    """Take the requested mode and check that the named inode is still locked."""
    fd = _guard_file(stack, directory, prepare=prepare)
    fcntl.flock(fd, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
    verify_file(directory, GUARD, fd)
    return fd
