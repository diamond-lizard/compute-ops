#!/usr/bin/env python3
# Guard short local state reads and installation changes at the stable root.
"""Never wait for the writer under a guard, upgrade a guard or replace its inode."""

import os
import threading
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from vast_engine.state import managed_paths as paths
from vast_engine.state.layout_entries import GUARD
from vast_engine.state.lock_paths import lock_guard
from vast_engine.state.locks import WriterLock
from vast_engine.state.schema import StateError


class _Held(threading.local):
    """Prevent a thread from waiting on its own open description."""

    def __init__(self) -> None:
        """Start with no guards in this thread."""
        self.roots: dict[tuple[int, tuple[int, int]], Guard] = {}


_HELD: Final = _Held()


@dataclass(frozen=True, slots=True, eq=False)
class Guard:
    """One live, thread-bound installation guard with a borrowed root handle."""

    root: Path
    identity: tuple[int, int]
    _directory: int
    _fd: int
    _writer: WriterLock | None

    def directory(self) -> int:
        """Validate this scope before using any name below the guarded root."""
        if _HELD.roots.get((os.getpid(), self.identity)) is not self:
            message = "Expired or foreign installation guard"
            raise StateError(message)
        if self._writer is not None:
            self._writer.require_root(self.root)
        paths.verify_directory(self.root, self._directory)
        paths.verify_file(self._directory, GUARD, self._fd)
        return self._directory

    def require_exclusive(self) -> WriterLock:
        """Return the verified owner only inside a live exclusive section."""
        if self._writer is None:
            message = "Exclusive installation guard required"
            raise StateError(message)
        self.directory()
        return self._writer


def _acquire(
    stack: ExitStack, root: Path, owner: WriterLock | None, *, prepare: bool
) -> Guard:
    """Check authority and reject re-entry before the blocking flock call."""
    path = root.resolve(strict=True)
    if prepare and owner is None:
        message = "Preparing an installation guard requires a writer"
        raise StateError(message)
    directory = owner.require_root(path) if owner else paths.pin_directory(stack, path)
    identity = paths.directory_identity(directory)
    if (os.getpid(), identity) in _HELD.roots:
        message = "Cannot nest or upgrade an installation guard"
        raise StateError(message)
    fd = lock_guard(stack, directory, exclusive=owner is not None, prepare=prepare)
    paths.verify_directory(path, directory)
    return Guard(path, identity, directory, fd, owner)


@contextmanager
def installation_guard(
    root: Path,
    *,
    exclusive: WriterLock | None = None,
    prepare: bool = False,
    active_only: bool = False,
) -> Iterator[Guard]:
    """Share the installation for local reads or exclude all users under W."""
    if exclusive is not None and (prepare or not active_only):
        exclusive.activity.require_idle()
    with ExitStack() as stack:
        try:
            held = _acquire(stack, root, exclusive, prepare=prepare)
        except OSError as error:
            message = f"Cannot guard {root}; check the installation lock and access"
            raise StateError(message) from error
        key = os.getpid(), held.identity
        stack.callback(_HELD.roots.pop, key)
        _HELD.roots[key] = held
        yield held
