#!/usr/bin/env python3
# Verify revision, durability and snapshot isolation with make pytest.
"""Exercise independent SQLite connections without contacting a provider."""

import sqlite3
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from state_support import ACCOUNT, SECOND, observed, staged

from compute_ops.core.state.bindings import account_id, bind
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.schema import MAX_INTEGER, StateError
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path


def test_reader_never_creates_or_changes_state(tmp_path: Path) -> None:
    missing = tmp_path / "missing.sqlite"
    with pytest.raises(StateError, match="Cannot open"):
        observed(missing)
    assert not missing.exists()
    path, _, first = staged(tmp_path)
    with snapshot(path) as db:
        assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            bind(db, SECOND)
    assert observed(path) == first


def test_writer_rechecks_durability_and_references_on_reopen(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    for _ in range(2):
        with change(path, owner, first, ACCOUNT) as db:
            assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
            assert db.execute("PRAGMA synchronous").fetchone() == (2,)
            assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)
    with connection(path, owner) as db, pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO binding VALUES ('vast', 'duplicate', 2)")


def test_reader_keeps_its_snapshot_through_a_batched_commit(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with snapshot(path) as reader:
        with change(path, owner, first, SECOND) as writer:
            bind(writer, replace(ACCOUNT, provider="third"))
        assert stamp(reader) == first
        assert account_id(reader, SECOND.provider) is None
    with snapshot(path) as fresh:
        assert stamp(fresh) == replace(first, revision=2)
        assert account_id(fresh, SECOND.provider) == SECOND.account_id
        assert account_id(fresh, "third") == ACCOUNT.account_id


def test_interrupt_rolls_back_binding_and_revision(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with pytest.raises(KeyboardInterrupt), change(path, owner, first, SECOND):
        raise KeyboardInterrupt
    with snapshot(path) as db:
        assert account_id(db, SECOND.provider) is None
        assert stamp(db) == first


def test_equally_numbered_replacement_and_stale_revision_fail(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    _, _, other = staged(other_dir)
    assert other.revision == first.revision
    for expected in (other, replace(first, revision=2)):
        with (
            pytest.raises(StateError, match="Stale"),
            change(path, owner, expected, SECOND),
        ):
            pytest.fail("stale state was accepted")
    assert observed(path) == first


def test_revision_overflow_rolls_back_work(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with connection(path, owner) as db:
        db.execute("UPDATE installation SET revision = ?", (MAX_INTEGER,))
    exhausted = replace(first, revision=MAX_INTEGER)
    with (
        pytest.raises(StateError, match="exhausted"),
        change(path, owner, exhausted, SECOND) as db,
    ):
        assert account_id(db, SECOND.provider) == SECOND.account_id
    with snapshot(path) as db:
        assert stamp(db) == exhausted
        assert account_id(db, SECOND.provider) is None
