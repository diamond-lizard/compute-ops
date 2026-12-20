#!/usr/bin/env python3
# Coordinate an overlapping WAL writer and reader.
"""Send real checkpoint and snapshot observations across a process pipe."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from state_support import ACCOUNT, SECOND

from compute_ops.core.state.bindings import account_id, bind
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import Installation, installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.transactions import Stamp, stamp, transaction

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path


def checkpoint_writer(root: Path, channel: Connection, first: Stamp) -> None:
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


def snapshot_reader(root: Path, channel: Connection, first: Stamp) -> None:
    """Check the old revision and a page not fetched before the second commit."""
    assert channel.poll(20)
    assert channel.recv_bytes() == b"ready"
    with installation(root) as tree, snapshot(tree) as db:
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
