#!/usr/bin/env python3
# Pin a private state directory and open its permanent writer lock safely.
"""Check named entries before opening and verify the locked inode afterwards."""

import os
import stat
from contextlib import ExitStack
from pathlib import Path
from typing import Final

from vast_engine.state.lock_descriptors import descriptor
from vast_engine.state.schema import StateError

_WRITER: Final = "writer.lock"
_FLAGS: Final = os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY


def _private(info: os.stat_result, *, directory: bool) -> None:
    """Reject unsafe ownership, access, entry type or regular-file aliases."""
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        message = "Expected a private state directory or lock owned by this user"
        raise StateError(message)
    if not directory and info.st_nlink != 1:
        message = "Refusing a multiply linked lock file"
        raise StateError(message)


def _entry(directory: int, name: str) -> os.stat_result:
    """Inspect a single name without opening even a hard-linked SQLite file."""
    return os.stat(name, dir_fd=directory, follow_symlinks=False)


def _missing_writer(directory: int) -> bool:
    """Permit first use only outside an already managed installation."""
    try:
        _private(_entry(directory, _WRITER), directory=False)
    except FileNotFoundError:
        return True
    return False


def _require_new_root(directory: int) -> None:
    """Never recreate a missing lock over active state or an existing guard."""
    for name in ("active", "installation.lock"):
        try:
            _entry(directory, name)
        except FileNotFoundError:
            continue
        if _missing_writer(directory):
            message = "Missing writer.lock; inspect managed state"
            raise StateError(message)


def open_writer(
    stack: ExitStack,
    root: Path,
    *,
    create: bool,
) -> tuple[int, int]:
    """Pin the root and open an independent description, never truncating W."""
    directory = stack.enter_context(descriptor(root, _FLAGS | os.O_DIRECTORY))
    _private(os.fstat(directory), directory=True)
    if _missing_writer(directory):
        if not create:
            message = f"Missing writer.lock in {root}; inspect state"
            raise StateError(message)
        _require_new_root(directory)
        try:
            flags = _FLAGS | os.O_CREAT | os.O_EXCL
            fd = stack.enter_context(descriptor(_WRITER, flags, directory=directory))
        except FileExistsError:
            _private(_entry(directory, _WRITER), directory=False)
        else:
            return directory, fd
    fd = stack.enter_context(descriptor(_WRITER, _FLAGS, directory=directory))
    _private(os.fstat(fd), directory=False)
    return directory, fd


def verify_writer(root: Path, directory: int, fd: int) -> None:
    """Require both the pinned root and the writer inode at their original names."""
    current = root.stat(follow_symlinks=False)
    named = _entry(directory, _WRITER)
    _private(current, directory=True)
    _private(named, directory=False)
    same_root = os.path.samestat(current, os.fstat(directory))
    if not same_root or not os.path.samestat(named, os.fstat(fd)):
        message = "State directory or writer lock changed during use"
        raise StateError(message)
