#!/usr/bin/env python3
# Create and always remove one private working directory for the database copy.
"""Own the directory by descriptor; never remove anything outside it."""

import os
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from vast_engine.state.backup_parent import named
from vast_engine.state.lock_descriptors import descriptor
from vast_engine.state.managed_paths import directory_identity, verify_directory
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from vast_engine.state.restore_verify_scratch import Scratch

PREFIX: Final = "restore-verify-"
_FLAGS: Final = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK


@dataclass(frozen=True, slots=True)
class Workspace:
    """The pinned working directory; its path is for SQLite's by-name open."""

    path: Path
    fd: int


def _discard(parent: int, name: str, fd: int) -> None:
    """Empty and remove the verified directory, SQLite companions included."""
    try:
        if named(parent, name) != directory_identity(fd):
            message = "Verification workspace was replaced; kept untouched"
            raise StateError(message)
        with os.scandir(fd) as entries:
            children = [entry.name for entry in entries]
        for child in children:
            os.unlink(child, dir_fd=fd)
        os.rmdir(name, dir_fd=parent)
    except OSError as error:
        message = f"Cannot remove private verification workspace {name}; kept"
        raise StateError(message) from error


@contextmanager
def workspace(parent: Scratch) -> Iterator[Workspace]:
    """Make a 0700 directory with a random name; remove it on every exit."""
    name = PREFIX + os.urandom(16).hex()
    os.mkdir(name, 0o700, dir_fd=parent.fd)
    with descriptor(name, _FLAGS, directory=parent.fd) as fd:
        space = Workspace(parent.path / name, fd)
        try:
            verify_directory(space.path, fd)
            yield space
        finally:
            _discard(parent.fd, name, fd)
