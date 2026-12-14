#!/usr/bin/env python3
# Hold one state area's writer lock across the entire library operation.
"""Authorise nested work by scope rather than reacquiring a process-wide lock."""

import errno
import fcntl
import os
import threading
from collections.abc import Iterator
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path

from vast_engine.state.lock_paths import open_writer, verify_creation, verify_writer
from vast_engine.state.operation_activity import Activity
from vast_engine.state.schema import StateError
from vast_engine.state.sqlite_runtime import managed
from vast_engine.state.state_root import prepare_root
from vast_engine.state.write_slot import WriteSlot


class WriterBusyError(StateError):
    """A different open description already holds the writer lock."""


@dataclass(slots=True)
class _Scope:
    """Bind the owning object to one process, thread and descriptor pair."""

    directory: int
    fd: int
    process: int = field(default_factory=os.getpid)
    thread: threading.Thread = field(default_factory=threading.current_thread)
    owner: WriterLock | None = None


@dataclass(frozen=True, slots=True, eq=False)
class WriterLock:
    """A borrowed writer capability; only its enclosing context owns the files."""

    root: Path
    _scope: _Scope
    activity: Activity = field(default_factory=Activity, init=False)
    write_slot: WriteSlot = field(default_factory=WriteSlot, init=False)

    def require_root(self, root: Path) -> int:
        """Check ownership and return the borrowed directory for guarded work."""
        scope = self._scope
        if (
            scope.owner is not self
            or scope.process != os.getpid()
            or scope.thread is not threading.current_thread()
        ):
            message = "Writer ownership has expired or belongs to another execution"
            raise StateError(message)
        try:
            verify_writer(self.root, scope.directory, scope.fd)
            matches = root.resolve(strict=True) == self.root
        except OSError as error:
            message = f"Cannot verify writer ownership for {self.root}"
            raise StateError(message) from error
        if not matches:
            message = "Writer belongs to a different state directory"
            raise StateError(message)
        return scope.directory


def _acquire(root: Path, fd: int) -> None:
    """Fail immediately on contention; do not mask filesystem errors as busy."""
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        if error.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
            raise
        message = f"State directory {root} is busy; check status or retry later"
        raise WriterBusyError(message) from error


@managed
def writer(root: Path, *, create: bool = False) -> Iterator[WriterLock]:
    """Take exclusive ownership, optionally preparing a private first-use root."""
    with ExitStack() as stack:
        try:
            path = prepare_root(root, create=create)
            directory, fd = open_writer(stack, path, create=create)
            _acquire(path, fd)
            verify_writer(path, directory, fd)
            verify_creation(directory, create=create)
        except OSError as error:
            message = f"Cannot lock state directory {root}; check access and layout"
            raise StateError(message) from error
        scope = _Scope(directory, fd)
        owner = WriterLock(path, scope)
        stack.callback(owner.activity.release)
        scope.owner = owner
        try:
            yield owner
        finally:
            scope.owner = None
