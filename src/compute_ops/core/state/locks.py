#!/usr/bin/env python3
# Hold one state area's writer lock across the entire library operation.
"""Authorise nested work by scope rather than reacquiring a process-wide lock."""

import os
import threading
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.state import lock_paths, sqlite_runtime, state_root
from compute_ops.core.state.operation_activity import Activity
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.write_slot import WriteSlot

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from compute_ops.core.state.publication_inputs import Protection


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
    sync_directory: Callable[[int], None]
    evidence: Protection | None
    activity: Activity = field(default_factory=Activity, init=False)
    write_slot: WriteSlot = field(default_factory=WriteSlot, init=False)

    def require_root(self, root: Path) -> int:
        """Check ownership and return the borrowed directory for guarded work."""
        scope = self._scope
        foreign = scope.owner is not self or scope.process != os.getpid()
        if foreign or scope.thread is not threading.current_thread():
            message = "Writer ownership has expired or belongs to another execution"
            raise StateError(message)
        try:
            lock_paths.verify_writer(self.root, scope.directory, scope.fd)
            matches = root.resolve(strict=True) == self.root
        except OSError as error:
            message = f"Cannot verify writer ownership for {self.root}"
            raise StateError(message) from error
        if not matches:
            message = "Writer belongs to a different state directory"
            raise StateError(message)
        return scope.directory


@contextmanager
def _writer(
    check: sqlite_runtime.Check,
    root: Path,
    *,
    create: bool = False,
    inputs: state_root.Inputs | None = None,
    sync_directory: Callable[[int], None] = os.fsync,
) -> Iterator[WriterLock]:
    """Take exclusive ownership, optionally preparing a private first-use root."""
    check()
    with ExitStack() as stack:
        try:
            path, evidence = state_root.prepare_root(root, create=create, inputs=inputs)
            locked = lock_paths.acquire_writer(stack, path, create=create)
        except OSError as error:
            message = f"Cannot lock state directory {root}; check access and layout"
            raise StateError(message) from error
        if locked is None:
            message = f"State directory {path} is busy; check status or retry later"
            raise WriterBusyError(message)
        scope = _Scope(*locked)
        owner = WriterLock(path, scope, sync_directory, evidence)
        stack.callback(owner.activity.release)
        scope.owner = owner
        try:
            yield owner
        finally:
            scope.owner = None


writer = sqlite_runtime.bind_runtime(_writer)
