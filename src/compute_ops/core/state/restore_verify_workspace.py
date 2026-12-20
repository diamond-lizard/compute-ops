#!/usr/bin/env python3
# Create and always remove one private working directory for the database copy.
"""Own the directory by descriptor; never remove anything outside it."""

import os
from contextlib import ExitStack, contextmanager, suppress
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.backup_parent import named
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import directory_identity, verify_directory
from compute_ops.core.state.restore_verify_cleanup import discard, discard_after
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.restore_verify_scratch import Scratch

PREFIX: Final = "restore-verify-"
_FLAGS: Final = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK


@dataclass(frozen=True, slots=True)
class Workspace:
    """The pinned working directory; its path is for SQLite's by-name open."""

    path: Path
    fd: int


def _made(parent: int, name: str) -> tuple[int, int] | None:
    """Identify the directory just created, or None when that cannot be shown."""
    try:
        return named(parent, name)
    except OSError:
        return None


def _abandon(parent: int, name: str, made: tuple[int, int]) -> None:
    """Remove a just-made empty directory, only while it is still that inode.

    Any failure keeps the directory; nothing raised here can replace the
    error that made the caller give up.
    """
    with suppress(OSError):
        if named(parent, name) == made:
            os.rmdir(name, dir_fd=parent)


def _opened(stack: ExitStack, parent: int, name: str) -> int:
    """Open the directory this call made, refusing any other inode.

    Without a recorded identity, or if the opened descriptor is another inode,
    the entry is not adopted and is left where it is.
    """
    made = _made(parent, name)
    if made is None:
        message = "Cannot identify the new verification workspace; kept untouched"
        raise StateError(message)
    try:
        fd = stack.enter_context(descriptor(name, _FLAGS, directory=parent))
    except OSError:
        _abandon(parent, name, made)
        raise
    if directory_identity(fd) != made:
        message = "Verification workspace was replaced; kept untouched"
        raise StateError(message)
    return fd


@contextmanager
def workspace(parent: Scratch) -> Iterator[Workspace]:
    """Make a 0700 directory with a random name; remove it on every exit.

    A failure in the body is never replaced by a cleanup failure: that one is
    attached to it as a note. After a clean body the cleanup failure is raised.
    """
    name = PREFIX + os.urandom(16).hex()
    os.mkdir(name, 0o700, dir_fd=parent.fd)
    with ExitStack() as stack:
        fd = _opened(stack, parent.fd, name)
        space = Workspace(parent.path / name, fd)
        try:
            verify_directory(space.path, fd)
            yield space
        except BaseException as error:
            discard_after(error, parent.fd, name, fd)
            raise
        discard(parent.fd, name, fd)
