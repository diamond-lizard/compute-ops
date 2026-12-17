#!/usr/bin/env python3
# Schedule reader and writer interleavings during make pytest.
"""Synchronise the real probe and commit with bounded waits instead of sleeps."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import TYPE_CHECKING

from attempt_support import identified
from deletion_support import LIVE
from operation_support import decision, update
from state_support import ACCOUNT

from vast_engine.state.attempts import Attempt, mark_unclear
from vast_engine.state.confirmation import confirm
from vast_engine.state.connections import connection
from vast_engine.state.history import archive
from vast_engine.state.installation import Installation, installation
from vast_engine.state.operation_probe import Liveness, probe
from vast_engine.state.rejections import Rejection, reject
from vast_engine.state.snapshots import ReportEvidence, observe

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from vast_engine.state.locks import WriterLock


def race(
    root: Path,
    *changes: Callable[[], None],
) -> ReportEvidence:
    """Pause after a real probe with its handle closed and G still shared."""
    barrier = Barrier(2, timeout=10)
    pending = iter(changes)

    def pause(tree: Installation, key: str) -> Liveness:
        result = probe(tree, key)
        if next(pending, None) is not None:
            barrier.wait()
            barrier.wait()
        return result

    with ThreadPoolExecutor(1) as pool:
        reader = pool.submit(observe, root, probe_lock=pause)
        try:
            _commit_changes(changes, barrier)
            return reader.result(timeout=10)
        finally:
            barrier.abort()


def _commit_changes(changes: tuple[Callable[[], None], ...], barrier: Barrier) -> None:
    """Keep each commit between one completed probe and the fresh read."""
    for change in changes:
        barrier.wait()
        change()
        barrier.wait()


def finish(owner: WriterLock, sent: Attempt, *, transfer: bool) -> None:
    """Commit a refusal and optionally archive it before the next read."""
    with update(owner) as db:
        reject(db, ACCOUNT, sent.attempt_id, Rejection.REFUSED, 2)
    if transfer:
        expected = decision(owner, 3).expected
        with installation(owner.root, owner) as tree, connection(tree.path, tree) as db:
            archive(db, expected, sent.op_id, 3)


def change_stage(owner: WriterLock, sent: Attempt) -> None:
    """Move an unfinished attempt into lookup."""
    with update(owner) as db:
        mark_unclear(db, ACCOUNT, sent.attempt_id, 2)


def identify(owner: WriterLock, sent: Attempt) -> None:
    """Publish the verified target in a second, distinct transaction."""
    with update(owner) as db:
        confirm(db, ACCOUNT, identified(sent, LIVE.identity.native_id, 3))
