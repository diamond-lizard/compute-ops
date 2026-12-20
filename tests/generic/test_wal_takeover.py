#!/usr/bin/env python3
# Check publication takeover and exchange with populated WAL evidence via make pytest.
"""Neither reused ancestors nor obsolete WAL and operation objects confer authority."""

import multiprocessing
import os
import signal
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from publication_support import publish_copy, storage
from state_support import ACCOUNT, SECOND
from wal_support import committed, sidecar

from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import ensure_bound
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path


def _mkdir(path: Path, pipe: Connection) -> None:
    path.mkdir(mode=0o700, parents=True)
    pipe.send_bytes(b"created")
    assert pipe.poll(30)


def _interrupt(path: Path) -> None:
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=_mkdir, args=(path, child))
    process.start()
    child.close()
    try:
        assert parent.poll(20)
        assert parent.recv_bytes() == b"created"
    finally:
        if process.is_alive():
            process.kill()
        parent.close()
        process.join(timeout=10)
        assert process.exitcode == -signal.SIGKILL
        process.close()


@pytest.mark.parametrize("complete", [False, True])
def test_creator_died_before_sync(tmp_path: Path, *, complete: bool) -> None:
    ancestor = tmp_path / "reused"
    root = ancestor / "state"
    reused = root if complete else ancestor
    _interrupt(reused)
    original = reused.stat()
    native = native_filesystem()
    flushed: list[int] = []

    def sync(fd: int) -> None:
        native.sync_directory(fd)
        flushed.append(os.fstat(fd).st_ino)

    media = storage(tmp_path, replace(native, sync_directory=sync))
    with writer(root, create=True) as owner:
        first = ensure_bound(owner, media, lambda: ACCOUNT)
    assert os.path.samestat(original, reused.stat())
    assert flushed[:3] == [p.stat().st_ino for p in (root, ancestor, tmp_path)]
    assert inspect_installation(root).observed == first


def test_replacement_cannot_reuse_old_sidecars(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = committed(root)
    old = [sidecar(root, suffix).stat() for suffix in ("-wal", "-shm")]
    installed = publish_copy(root, replace(first, revision=2), storage(tmp_path))
    assert installed.installation_id != first.installation_id
    for suffix, before in zip(("-wal", "-shm"), old, strict=True):
        current = sidecar(root, suffix)
        if current.exists():
            assert not os.path.samestat(current.stat(), before)
    assert (SECOND.provider, SECOND.account_id) in local_evidence(root).bindings
    assert inspect_installation(root).recovery is not None
    assert not list(root.glob("stage-*"))
