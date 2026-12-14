#!/usr/bin/env python3
# Verify reader lock survival under external WAL checkpoint pressure with make pytest.
"""Closing a raw SQLite inode could release another thread's POSIX locks."""

import multiprocessing
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from multiprocessing.connection import Connection
from pathlib import Path

import pytest
from installation_support import install
from state_support import ACCOUNT, SECOND

from vast_engine.state.bindings import account_id, bind
from vast_engine.state.connections import connection
from vast_engine.state.database import snapshot
from vast_engine.state.installation import Installation, installation
from vast_engine.state.locks import writer
from vast_engine.state.pin_slots import slot_name
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence
from vast_engine.state.transactions import Stamp, stamp, transaction


def _pressure(root: Path, channel: Connection, first: Stamp) -> None:
    """Commit both sides of a pinned snapshot; only the test writer checkpoints."""
    with (
        channel,
        writer(root) as owner,
        installation(root, owner) as tree,
        connection(tree.path, tree) as db,
    ):
        with transaction(db, first):
            rows = ((f"extra-{i:03}", ACCOUNT.account_id) for i in range(256))
            db.executemany("INSERT INTO binding VALUES (?, ?, 1)", rows)
        channel.send_bytes(b"ready")
        assert channel.poll(20)
        assert channel.recv_bytes() == b"pinned"
        with transaction(db, replace(first, revision=2)):
            bind(db, SECOND)
        checkpoint = "PRAGMA wal_checkpoint(TRUNCATE)"
        assert db.execute(checkpoint).fetchone()[0] == 1
        channel.send_bytes(b"blocked")
        assert channel.poll(20)
        assert channel.recv_bytes() == b"closed"
        assert db.execute(checkpoint).fetchone()[0] == 0


def _inspect_alias(tree: Installation) -> None:
    """Even a pin alias must not open and close the shared-memory inode."""
    path = tree.path
    alias = path.parent / "known-hosts" / slot_name(2)
    alias.hardlink_to(path.with_name(path.name + "-shm"))
    try:
        with pytest.raises(StateError, match="linked"):
            tree.pin(2)
    finally:
        alias.unlink()


def _overlap(root: Path, channel: Connection, first: Stamp) -> None:
    """Check the old revision and a page not fetched before the second commit."""
    assert channel.poll(20)
    assert channel.recv_bytes() == b"ready"
    with installation(root) as tree, snapshot(tree.path) as db:
        pinned = stamp(db)
        assert pinned == replace(first, revision=2)
        with ThreadPoolExecutor(1) as pool:
            check = pool.submit(local_evidence, root)
            assert check.result(timeout=10).observed == pinned
        _inspect_alias(tree)
        channel.send_bytes(b"pinned")
        assert channel.poll(20)
        assert channel.recv_bytes() == b"blocked"
        assert account_id(db, "extra-000") == ACCOUNT.account_id
        assert account_id(db, SECOND.provider) is None
        assert stamp(db) == pinned
    channel.send_bytes(b"closed")


def test_overlapping_readers_keep_wal_protection(tmp_path: Path) -> None:
    first = install(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    parent, worker = ctx.Pipe()
    child = ctx.Process(target=_pressure, args=(tmp_path, worker, first))
    child.start()
    worker.close()
    try:
        _overlap(tmp_path, parent, first)
        child.join(timeout=15)
        assert child.exitcode == 0
    finally:
        parent.close()
        if child.is_alive():
            child.kill()
            child.join(timeout=10)
        child.close()
    assert (SECOND.provider, SECOND.account_id) in local_evidence(tmp_path).bindings
