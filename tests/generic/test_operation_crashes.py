#!/usr/bin/env python3
# Kill a real writer on both sides of the operation transaction with make pytest.
"""Check guard exclusion and atomic outcomes before any caller can dispatch."""

import fcntl
import multiprocessing
import signal
from functools import partial
from typing import TYPE_CHECKING

import pytest
from handoff_barrier import boundary
from handoff_support import check_outcome, exhausted, explicit
from installation_support import install
from operation_support import busy, decision, start

from compute_ops.core.state import operation_handoff, operations
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path


def _pause(pipe: Connection) -> None:
    pipe.send_bytes(b"paused")
    assert pipe.poll(20)


def _stop(root: Path, pipe: Connection, *, linked: bool, after: bool) -> None:
    with writer(root) as owner, pytest.MonkeyPatch.context() as patch:
        if linked:
            intent, reply = explicit(owner)
            pipe.send_bytes(intent.delete_id.encode())
        target = operation_handoff if linked else operations
        cut = partial(boundary, pause=partial(_pause, pipe), after=after)
        patch.setattr(target, "write", cut)
        if linked:
            operation_handoff.settle(
                owner, decision(owner, 12), reply, continue_cleanup=True
            )
        else:
            start(owner)


@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("linked", [False, True])
def test_crash_during_first_write_or_linked_transfer(
    tmp_path: Path,
    *,
    linked: bool,
    after: bool,
) -> None:
    old = exhausted(tmp_path) if linked else None
    if old is None:
        install(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(
        target=_stop,
        args=(tmp_path, child),
        kwargs={"linked": linked, "after": after},
    )
    process.start()
    child.close()
    try:
        assert parent.poll(15)
        new = parent.recv_bytes().decode() if linked else ""
        assert parent.poll(15)
        assert parent.recv_bytes() == b"paused"
        locks = list((tmp_path / "active" / "operations").glob("*.lock"))
        assert len(locks) == (2 if linked else 1)
        assert all(busy(tmp_path, path.stem) for path in locks)
        with (
            (tmp_path / "installation.lock").open("rb") as guard,
            pytest.raises(BlockingIOError),
        ):
            fcntl.flock(guard, fcntl.LOCK_SH | fcntl.LOCK_NB)
    finally:
        if process.is_alive():
            process.kill()
        parent.close()
        process.join(timeout=10)
        assert process.exitcode == -signal.SIGKILL
        process.close()
    assert not any(busy(tmp_path, path.stem) for path in locks)
    if old is not None:
        check_outcome(tmp_path, old, new, committed=after)
    else:
        with installation(tmp_path) as tree, snapshot(tree) as db:
            rows = db.execute("SELECT op_id FROM operation").fetchall()
            assert rows == ([(locks[0].stem,)] if after else [])
