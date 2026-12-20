#!/usr/bin/env python3
# Hold the state writer lock in a real second process while a test reads.
"""The child owns the lock; the parent proves it is held, then releases it."""

import multiprocessing
import signal
from contextlib import contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.state.locks import WriterBusyError, writer

if TYPE_CHECKING:
    from collections.abc import Iterator
    from multiprocessing.connection import Connection
    from pathlib import Path


def _hold(root: Path, channel: Connection) -> None:
    """Take the writer, announce it and keep it until told to leave."""
    with channel, writer(root):
        channel.send_bytes(b"held")
        channel.poll(30)


def _proved(root: Path) -> bool:
    """Return whether a writer is refused because another process holds it."""
    try:
        with writer(root):
            return False
    except WriterBusyError:
        return True


@contextmanager
def held_by_child(root: Path) -> Iterator[None]:
    """Run the body while another process holds the writer; kill it afterwards."""
    ctx = multiprocessing.get_context("spawn")
    parent, worker = ctx.Pipe()
    child = ctx.Process(target=_hold, args=(root, worker))
    child.start()
    worker.close()
    try:
        assert parent.poll(20)
        assert parent.recv_bytes() == b"held"
        assert _proved(root)
        yield
        assert _proved(root)
    finally:
        child.kill()
        child.join(timeout=15)
        parent.close()
    assert child.exitcode == -signal.SIGKILL
    child.close()
