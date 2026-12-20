#!/usr/bin/env python3
# Drive independent SQLite writers to deterministic WAL boundaries with make pytest.
"""Keep real calls and locks intact while the parent inspects contention."""

import sys
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from state_support import SECOND

from compute_ops.core.state.bindings import bind
from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.transactions import Stamp, transaction

if TYPE_CHECKING:
    import sqlite3
    from multiprocessing.connection import Connection
    from pathlib import Path


@dataclass(slots=True)
class Barriers:
    """Observe commit, checkpoint and native close, never simulate their results."""

    channel: Connection
    db: sqlite3.Connection

    def pause(self, event: bytes) -> None:
        """Require a positive release at each distinct event."""
        self.channel.send_bytes(event)
        assert self.channel.poll(20)
        assert self.channel.recv_bytes() == event

    def trace(self, sql: str) -> None:
        """Pause on the real connection before entering each SQL operation."""
        if sql == "COMMIT":
            self.pause(b"commit")
        elif sql == "PRAGMA wal_checkpoint(TRUNCATE)":
            self.pause(b"checkpoint")

    def profile(self, _: object, event: str, function: object) -> None:
        """Observe both sides of SQLite close, before releasing writer ownership."""
        if event not in ("c_call", "c_return"):
            return
        if getattr(function, "__self__", None) is not self.db:
            return
        if getattr(function, "__name__", None) == "close":
            self.pause(b"closing" if event == "c_call" else b"closed")


def hold(root: Path, first: Stamp, channel: Connection, *, crash: bool) -> None:
    """Keep a committed, uncheckpointed frame until killed or allowed to proceed."""
    try:
        with (
            channel,
            writer(root) as owner,
            installation(root, owner) as tree,
            connection(tree.path, tree) as db,
        ):
            _commit(db, first, channel, crash=crash)
    finally:
        sys.setprofile(None)


def _commit(
    db: sqlite3.Connection,
    first: Stamp,
    channel: Connection,
    *,
    crash: bool,
) -> None:
    barriers = Barriers(channel, db)
    if not crash:
        db.set_trace_callback(barriers.trace)
    with transaction(db, first):
        bind(db, SECOND)
    barriers.pause(b"committed")
    assert db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() == (0, 0, 0)
    db.set_trace_callback(None)
    # Ensure there is fresh work for the automatic checkpoint at final close.
    with transaction(db, replace(first, revision=first.revision + 1)):
        bind(db, replace(SECOND, provider="third"))
    sys.setprofile(barriers.profile)
