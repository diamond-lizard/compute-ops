#!/usr/bin/env python3
# Reserve, resume or retire a single execution under exclusive installation access.
"""The file survives the executing process and all SQLite record changes."""

import fcntl
import os
from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.managed_paths import (
    create_lock,
    open_existing,
    pin_directory,
    private_file,
    verify_file,
)
from compute_ops.core.state.operation_ids import lock_name
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.installation import Installation


def _directory(stack: ExitStack, tree: Installation) -> int:
    path = tree.path.parent / "operations"
    return pin_directory(stack, path, tree.directory(exclusive=True))


def _lock(directory: int, name: str, fd: int, *, new: bool) -> None:
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        message = f"Operation lock is busy: {name}"
        raise StateError(message) from error
    verify_file(directory, name, fd)
    if new:
        os.fsync(fd)
        os.fsync(directory)


def acquire(
    files: ExitStack,
    tree: Installation,
    op_id: str,
    *,
    new: bool,
) -> None:
    """Transfer only the file descriptor, not an open tree, to the caller."""
    name = lock_name(op_id)
    with ExitStack() as paths:
        try:
            directory = _directory(paths, tree)
            opener = create_lock if new else open_existing
            fd = opener(files, directory, name)
            _lock(directory, name, fd, new=new)
        except OSError as error:
            message = f"Cannot secure operation lock {name}; inspect local state"
            raise StateError(message) from error


def names(tree: Installation) -> list[str]:
    """List every entry of the operations directory, whatever its kind."""
    with ExitStack() as paths:
        return os.listdir(_directory(paths, tree))


def remove_idle(tree: Installation, op_id: str) -> bool:
    """After proving obsolescence, close the idle lock before unlinking it."""
    name = lock_name(op_id)
    with ExitStack() as paths:
        directory = _directory(paths, tree)
        try:
            original = private_file(directory, name)
        except FileNotFoundError:
            return False
        with ExitStack() as files:
            fd = open_existing(files, directory, name)
            _lock(directory, name, fd, new=False)
        if not os.path.samestat(original, private_file(directory, name)):
            message = "Operation lock changed during retirement"
            raise StateError(message)
        os.unlink(name, dir_fd=directory)
        return True
