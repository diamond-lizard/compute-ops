#!/usr/bin/env python3
# Check lock lifetime across a surviving child with make pytest.
"""Neither fork nor spawn may extend or shorten the parent's exclusion."""

import multiprocessing
import signal
from typing import TYPE_CHECKING, Literal

import pytest

from compute_ops.core.state.locks import WriterBusyError, WriterLock, writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path


def _survive(channel: Connection, inherited: WriterLock | None) -> None:
    """Reject borrowed authority and answer after the original owner is dead."""
    if inherited is not None:
        with pytest.raises(StateError, match="another execution"):
            inherited.require_root(inherited.root)
    with channel:
        channel.send_bytes(b"ready")
        assert channel.poll(20)
        assert channel.recv_bytes() == b"alive?"
        channel.send_bytes(b"alive")


def _launch(
    root: Path,
    channel: Connection,
    method: Literal["fork", "spawn"],
) -> None:
    """Start a real child after acquisition, then stay alive holding the writer."""
    with channel, writer(root, create=True) as owner:
        inherited = owner if method == "fork" else None
        ctx = (
            multiprocessing.get_context("fork")
            if method == "fork"
            else multiprocessing.get_context("spawn")
        )
        child = ctx.Process(target=_survive, args=(channel, inherited))
        child.start()
        channel.close()
        child.join(timeout=25)
        if child.is_alive():
            child.kill()
            child.join(timeout=10)


@pytest.mark.parametrize("method", ["fork", "spawn"])
def test_surviving_child_neither_unlocks_nor_retains_writer(
    tmp_path: Path,
    method: Literal["fork", "spawn"],
) -> None:
    ctx = multiprocessing.get_context("spawn")
    parent, worker = ctx.Pipe()
    process = ctx.Process(target=_launch, args=(tmp_path, worker, method))
    process.start()
    worker.close()
    try:
        assert parent.poll(15)
        assert parent.recv_bytes() == b"ready"
        with pytest.raises(WriterBusyError), writer(tmp_path):
            pytest.fail("the child released its parent's lock")
        process.kill()
        process.join(timeout=10)
        assert process.exitcode == -signal.SIGKILL
        with writer(tmp_path):
            parent.send_bytes(b"alive?")
            assert parent.poll(10)
            assert parent.recv_bytes() == b"alive"
    finally:
        parent.close()
        if process.is_alive():
            process.kill()
            process.join(timeout=10)
        process.close()
