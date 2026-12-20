#!/usr/bin/env python3
# Verify reader lock survival under external WAL checkpoint pressure with make pytest.
"""Closing a raw SQLite inode could release another thread's POSIX locks."""

import multiprocessing
from typing import TYPE_CHECKING

from installation_support import install
from installation_wal_support import checkpoint_writer, snapshot_reader
from state_support import SECOND

from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path


def test_overlapping_readers_keep_wal_protection(tmp_path: Path) -> None:
    first = install(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    parent, worker = ctx.Pipe()
    child = ctx.Process(target=checkpoint_writer, args=(tmp_path, worker, first))
    child.start()
    worker.close()
    try:
        snapshot_reader(tmp_path, parent, first)
        child.join(timeout=15)
        assert child.exitcode == 0
    finally:
        parent.close()
        if child.is_alive():
            child.kill()
            child.join(timeout=10)
        child.close()
    assert (SECOND.provider, SECOND.account_id) in local_evidence(tmp_path).bindings
