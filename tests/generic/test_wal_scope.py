#!/usr/bin/env python3
# Check cursor, handle and WAL policy lifetimes with make pytest.
"""An unfinished result must not keep an installation open after its guard."""

import sqlite3
import sys
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from state_support import ACCOUNT, staged
from wal_support import fresh, sidecar

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("writable", [True, False])
def test_partial_results_cannot_delay_close(tmp_path: Path, *, writable: bool) -> None:
    root = tmp_path / "state"
    first = fresh(root)
    query = "SELECT name FROM sqlite_schema ORDER BY name"
    with writer(root) as owner, installation(root, owner) as tree:
        with connection(tree, tree if writable else None) as db:
            direct = db.execute(query)
            explicit = db.cursor().execute(query)
            rows = db.execute(query)
            assert next(rows) == direct.fetchone()
            assert explicit.fetchone() is not None
            assert stamp(db) == first
        _closed(direct, explicit, rows)
        with connection(tree.path, tree) as db:
            assert db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() == (0, 0, 0)
    assert not sidecar(root, "-wal").exists()


def _closed(*cursors: sqlite3.Cursor) -> None:
    for cursor in cursors:
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            cursor.fetchone()


def test_failure_during_configuration_does_not_keep_the_slot(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with closing(sqlite3.connect(path, autocommit=True)) as raw:
        assert raw.execute("PRAGMA journal_mode = DELETE").fetchone() == ("delete",)
    with pytest.raises(StateError, match="WAL required"), connection(path, owner):
        pytest.fail("converted an existing database")
    with closing(sqlite3.connect(path, autocommit=True)) as raw:
        assert raw.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        assert raw.execute("PRAGMA journal_mode = WAL").fetchone() == ("wal",)
    with connection(path, owner) as db:
        assert stamp(db) == first


def _interrupt(db: sqlite3.Connection, pending: list[sqlite3.Cursor]) -> None:
    pending.append(db.execute("SELECT name FROM sqlite_schema"))
    raise KeyboardInterrupt


def test_interruption_releases_slot_and_statements(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    pending: list[sqlite3.Cursor] = []
    with pytest.raises(KeyboardInterrupt), change(path, owner, first, ACCOUNT) as db:
        _interrupt(db, pending)
    (partial,) = pending
    _closed(partial)
    with connection(path, owner) as reopened:
        assert stamp(reopened) == first
        assert reopened.execute("PRAGMA busy_timeout").fetchone() == (0,)
        assert reopened.execute("PRAGMA synchronous").fetchone() == (2,)
        if sys.platform == "darwin":
            assert reopened.execute("PRAGMA fullfsync").fetchone() == (1,)
            assert reopened.execute("PRAGMA checkpoint_fullfsync").fetchone() == (1,)


def test_readers_cannot_checkpoint_leave_wal_or_attach(tmp_path: Path) -> None:
    path, _, first = staged(tmp_path)
    with snapshot(path) as db:
        assert db.getconfig(sqlite3.SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE)
        assert db.execute("PRAGMA query_only").fetchone() == (1,)
        with pytest.raises(sqlite3.DatabaseError, match="authorized"):
            db.execute("PRAGMA main.WAL_CHECKPOINT(TRUNCATE)")
        with pytest.raises(sqlite3.DatabaseError, match="authorized"):
            db.execute("ATTACH DATABASE ':memory:' AS other")
        with pytest.raises(sqlite3.DatabaseError, match="authorized"):
            db.execute("PRAGMA main.Journal_Mode = DELETE")
        assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        with pytest.raises(StateError, match="blob handles"):
            db.blobopen("binding", "provider", 1, readonly=True)
        assert stamp(db) == first
