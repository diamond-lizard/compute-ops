#!/usr/bin/env python3
# Run deterministic cross-process writer exclusion with make pytest.
"""A competing writer cannot dispatch, even while the owner is outside SQLite."""

import multiprocessing
import signal
from typing import TYPE_CHECKING

import pytest

from compute_ops.core.state.locks import WriterBusyError, writer

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path


def _hold(root: Path, channel: Connection) -> None:
    """Confirm ownership, then stay outside any transaction until released."""
    with channel, writer(root, create=True) as owner:
        owner.require_root(root)
        channel.send_bytes(b"held")
        assert channel.poll(15)
        assert channel.recv_bytes() == b"finish"


def _attempt(root: Path, requests: list[str]) -> None:
    """Expose any accidental entry into the simulated dispatch boundary."""
    with writer(root, create=True):
        requests.append("send")


def _contend(root: Path, channel: Connection) -> None:
    """Try a real second writer and preserve all existing state."""
    assert channel.poll(15)
    assert channel.recv_bytes() == b"held"
    requests: list[str] = []
    before = (root / "writer.lock").stat()
    with pytest.raises(WriterBusyError, match="retry later"):
        _attempt(root, requests)
    assert not requests
    assert (root / "record").read_bytes() == b"unchanged"
    assert (root / "writer.lock").stat().st_ino == before.st_ino


@pytest.mark.parametrize("kill", [False, True])
def test_owner_exit_releases_the_same_lock(tmp_path: Path, *, kill: bool) -> None:
    (tmp_path / "record").write_bytes(b"unchanged")
    ctx = multiprocessing.get_context("spawn")
    parent, worker = ctx.Pipe()
    child = ctx.Process(target=_hold, args=(tmp_path, worker))
    child.start()
    worker.close()
    try:
        _contend(tmp_path, parent)
        inode = (tmp_path / "writer.lock").stat().st_ino
        if kill:
            child.kill()
        else:
            parent.send_bytes(b"finish")
        child.join(timeout=15)
        assert child.exitcode == (-signal.SIGKILL if kill else 0)
        with writer(tmp_path):
            assert (tmp_path / "writer.lock").stat().st_ino == inode
    finally:
        parent.close()
        if child.is_alive():
            child.kill()
            child.join(timeout=15)
        child.close()
