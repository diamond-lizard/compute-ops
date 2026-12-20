#!/usr/bin/env python3
# Pin the trusted private scratch parent and keep it away from the backup.
"""Refuse a scratch directory that is, or lies below, the backup being verified."""

import os
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import directory_identity, pin_directory
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Collection, Iterator
    from pathlib import Path

_UP: Final = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK
_LIMIT: Final = 256


@dataclass(frozen=True, slots=True)
class Scratch:
    """A pinned, owner-only directory under which private copies are made."""

    path: Path
    fd: int


def _top(chain: list[tuple[int, int]]) -> bool:
    return len(chain) > 1 and chain[-1] == chain[-2]


def ancestry(fd: int) -> list[tuple[int, int]]:
    """Identify a directory and every ancestor by descriptor, up to the root.

    Symbolic links and aliases in the spelled path are irrelevant: only the
    inode chain reached through ``..`` from the pinned descriptor counts.
    """
    chain = [directory_identity(fd)]
    with ExitStack() as stack:
        current = fd
        while not _top(chain) and len(chain) <= _LIMIT:
            current = stack.enter_context(descriptor("..", _UP, directory=current))
            chain.append(directory_identity(current))
    if not _top(chain):
        message = "Scratch directory is nested too deeply to verify"
        raise StateError(message)
    return chain


def require_outside(fd: int, forbidden: Collection[tuple[int, int]]) -> None:
    """Fail closed unless no inode of ``forbidden`` is the scratch or above it."""
    try:
        chain = ancestry(fd)
    except OSError as error:
        message = "Cannot prove the scratch directory is outside the backup"
        raise StateError(message) from error
    if not set(forbidden).isdisjoint(chain):
        message = "Scratch directory is inside the backup being verified"
        raise StateError(message)


@contextmanager
def pinned_scratch(
    path: Path, forbidden: Collection[tuple[int, int]]
) -> Iterator[Scratch]:
    """Pin ``path`` (private, owner-only, not a link) and prove it is outside.

    Runs before anything is created, so a refused scratch leaves no trace.
    """
    with ExitStack() as stack:
        try:
            fd = pin_directory(stack, path)
        except OSError as error:
            message = "Cannot open the scratch directory safely"
            raise StateError(message) from error
        require_outside(fd, forbidden)
        yield Scratch(path, fd)
