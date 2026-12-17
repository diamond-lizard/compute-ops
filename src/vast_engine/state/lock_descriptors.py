#!/usr/bin/env python3
# Scope descriptors used by the state lock library, including across Python forks.
"""Close inherited copies without unlocking the parent's open file description."""

import os
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Lock
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@dataclass(slots=True)
class _Registry:
    """Serialize fork with descriptor bookkeeping, never with lock contention."""

    mutex: Lock = field(default_factory=Lock)
    live: set[int] = field(default_factory=set)
    installed: bool = False

    def install(self) -> None:
        """Register once, under the mutex, before the first managed open."""
        if not self.installed:
            os.register_at_fork(
                before=self.before_fork,
                after_in_parent=self.mutex.release,
                after_in_child=self.child,
            )
            self.installed = True

    def before_fork(self) -> None:
        """Keep the descriptor inventory stable until fork returns."""
        self.mutex.acquire()

    def child(self) -> None:
        """Drop only inherited references; never issue LOCK_UN in the child."""
        for fd in self.live:
            os.close(fd)
        self.live.clear()
        self.mutex.release()


_REGISTRY: Final = _Registry()


@contextmanager
def descriptor(
    path: Path | str,
    flags: int,
    *,
    directory: int | None = None,
) -> Iterator[int]:
    """Open a non-inheritable coordination file and close it in its owner only."""
    process = os.getpid()
    with _REGISTRY.mutex:
        _REGISTRY.install()
        fd = os.open(path, flags | os.O_CLOEXEC, 0o600, dir_fd=directory)
        _REGISTRY.live.add(fd)
    try:
        yield fd
    finally:
        if os.getpid() == process:
            _close(fd)


def _close(fd: int) -> None:
    """Remove the exact descriptor before close can make its number reusable."""
    with _REGISTRY.mutex:
        _REGISTRY.live.remove(fd)
        os.close(fd)
