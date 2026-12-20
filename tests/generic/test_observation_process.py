#!/usr/bin/env python3
# Verify live and interrupted stages in independent processes with make pytest.
"""Killing the writer changes lock evidence without advancing the revision."""

import multiprocessing
import signal
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from observation_support import advance

from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.snapshots import observe

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path


def _hold(root: Path, stage: str, channel: Connection) -> None:
    with channel, writer(root) as owner:
        key = advance(owner, stage)
        channel.send_bytes(key.encode())
        assert channel.poll(30)


@pytest.mark.parametrize(
    "stage",
    [
        "volume_create",
        "instance_create",
        "ssh",
        "mount",
        "completion",
        "cleanup_instance",
        "cleanup_volume",
    ],
)
def test_killed_writer_with_unchanged_revision(tmp_path: Path, stage: str) -> None:
    install(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=_hold, args=(tmp_path, stage, child))
    process.start()
    child.close()
    try:
        assert parent.poll(20)
        key = parent.recv_bytes().decode()
        before = observe(tmp_path)
        (running,) = before.operations
        assert running.work.outcome.stage == stage
        assert running.work.outcome.op_id == key
        assert running.liveness is Liveness.ACTIVE
        with pytest.raises(WriterBusyError), writer(tmp_path):
            pytest.fail("a competing writer entered during the operation")
    finally:
        if process.is_alive():
            process.kill()
        parent.close()
        process.join(timeout=10)
        assert process.exitcode == -signal.SIGKILL
        process.close()
    with writer(tmp_path):
        after = observe(tmp_path)
    (stopped,) = after.operations
    assert stopped.liveness is Liveness.INACTIVE
    assert stopped.work == running.work
    assert before.observed == after.observed
