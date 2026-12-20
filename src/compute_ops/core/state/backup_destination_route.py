#!/usr/bin/env python3
# Open an explicit destination parent without following any symlink.
"""Walk each component by descriptor, then check the parent's safety."""

import os
import stat
from pathlib import Path
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.backup_parent import (
    Parent,
    require_component,
    verify_parent,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from contextlib import ExitStack

_DIR: Final = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


def _walk(parts: tuple[str, ...]) -> int:
    """Open the anchor, then each child relative to its already pinned parent."""
    fd = os.open(parts[0], _DIR)
    try:
        for part in parts[1:]:
            child = os.open(part, _DIR, dir_fd=fd)
            os.close(fd)
            fd = child
    except BaseException:
        os.close(fd)
        raise
    return fd


def _require_usable(fd: int, path: Path) -> None:
    """Leave the user's mode alone; refuse only shared, unprotected parents."""
    info = os.fstat(fd)
    sticky = info.st_mode & stat.S_ISVTX and info.st_uid in (os.geteuid(), 0)
    if info.st_mode & 0o022 and not sticky:
        message = f"Backup parent is writable by others without sticky: {path}"
        raise StateError(message)
    if not os.access(".", os.W_OK | os.X_OK, dir_fd=fd, effective_ids=True):
        message = f"Cannot write to the backup parent: {path}"
        raise StateError(message)


def parent_route(stack: ExitStack, to: Path) -> tuple[Parent, str]:
    """Pin the existing real parent of `to`; return it and the final name."""
    if ".." in to.parts or any("\x00" in part for part in to.parts):
        message = "Backup destination may not contain '..' or NUL"
        raise StateError(message)
    absolute = to if to.is_absolute() else Path.cwd() / to
    require_component(absolute.name)
    try:
        fd = _walk(absolute.parent.parts)
    except OSError as error:
        message = (
            "Backup destination parent must be an existing real directory "
            f"without symlinks: {absolute.parent}"
        )
        raise StateError(message) from error
    stack.callback(os.close, fd)
    parent = Parent(absolute.parent, fd)
    verify_parent(parent)
    _require_usable(fd, parent.path)
    return parent, absolute.name
