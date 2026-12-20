#!/usr/bin/env python3
# Orchestrate disposable WAL child processes with make pytest.
"""Use a private spawn and positive barriers for both normal and abrupt close."""

import multiprocessing
import signal
from contextlib import contextmanager
from typing import TYPE_CHECKING

from publication_support import storage
from state_support import ACCOUNT
from wal_process import hold

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import ensure_bound

if TYPE_CHECKING:
    from collections.abc import Iterator
    from multiprocessing.connection import Connection
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp


def fresh(root: Path) -> Stamp:
    """Create through the private publisher, not through an assumed empty schema."""
    with writer(root, create=True) as owner:
        return ensure_bound(owner, storage(root.parent), lambda: ACCOUNT)


@contextmanager
def running(root: Path, first: Stamp, *, crash: bool) -> Iterator[Connection]:
    """Reject early exits and bound teardown even on a failed parent assertion."""
    ctx = multiprocessing.get_context("spawn")
    parent, worker = ctx.Pipe()
    process = ctx.Process(
        target=hold,
        args=(root, first, worker),
        kwargs={"crash": crash},
    )
    process.start()
    worker.close()
    try:
        yield parent
        if crash:
            process.kill()
        process.join(timeout=20)
        assert process.exitcode == (-signal.SIGKILL if crash else 0)
    finally:
        parent.close()
        if process.is_alive():
            process.kill()
            process.join(timeout=10)
        process.close()


def committed(root: Path) -> Stamp:
    """Kill the child after a proven commit but before checkpoint or close."""
    first = fresh(root)
    with running(root, first, crash=True) as channel:
        expect(channel, b"committed")
    assert sidecar(root, "-wal").stat().st_size > 0
    return first


def expect(channel: Connection, event: bytes) -> None:
    """Require the requested phase rather than assuming a scheduled pause."""
    assert channel.poll(20)
    assert channel.recv_bytes() == event


def sidecar(root: Path, suffix: str) -> Path:
    """Return a test database filename without inspecting a live SQLite inode."""
    return root / "active" / (DATABASE + suffix)
