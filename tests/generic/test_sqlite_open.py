#!/usr/bin/env python3
# Observe native SQLite open attempts in a disposable child only.
"""Prove refusal prevents even a transient opening of existing state."""

import multiprocessing
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from state_support import staged

from compute_ops.core.state.connections import _connection, connection
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sqlite_runtime import require_reader_api
from compute_ops.core.state.transactions import atomic, stamp, transaction

if TYPE_CHECKING:
    from pathlib import Path


def _unsupported() -> None:
    require_reader_api(None, sqlite3.Connection)


def _observe(path: Path) -> tuple[int, int]:
    """Audit one rejected read and a positive control on the same database."""
    opens = 0

    def count(event: str, _arguments: tuple[object, ...]) -> None:
        nonlocal opens
        if event == "sqlite3.connect":
            opens += 1

    sys.addaudithook(count)
    refused = _connection(_unsupported, path)
    with pytest.raises(StateError, match="checkpoint-on-close"), refused:
        pytest.fail("admitted an unsupported runtime")
    rejected = opens
    with connection(path) as db:
        assert stamp(db).revision == 1
    return rejected, opens


def test_no_open_before_admission(tmp_path: Path) -> None:
    path, _, _ = staged(tmp_path)
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=1, mp_context=context) as pool:
        result = pool.submit(_observe, path).result(timeout=15)
    assert result == (0, 1)


def test_busy_wal_open_fails_closed_then_recovers(tmp_path: Path) -> None:
    path, _, first = staged(tmp_path)
    with closing(sqlite3.connect(path, autocommit=True)) as other:
        mode = other.execute("PRAGMA locking_mode=EXCLUSIVE").fetchone()
        assert mode == ("exclusive",)
        other.execute("BEGIN EXCLUSIVE")
        with pytest.raises(StateError) as failure, connection(path):
            pytest.fail("entered a locked database")
        cause = failure.value.__cause__
        assert isinstance(cause, sqlite3.OperationalError)
        assert cause.sqlite_errorcode == sqlite3.SQLITE_BUSY
    with connection(path) as reopened:
        assert stamp(reopened) == first
        assert reopened.execute("PRAGMA busy_timeout").fetchone() == (0,)


def test_busy_write_is_not_reported_as_an_access_problem(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with (
        connection(path, owner) as db,
        closing(sqlite3.connect(path, autocommit=True)) as other,
    ):
        other.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError) as failure, transaction(db, first):
            pytest.fail("entered a write locked by another connection")
        assert failure.value.sqlite_errorcode == sqlite3.SQLITE_BUSY


def test_undecodable_text_in_a_write_keeps_its_own_error(tmp_path: Path) -> None:
    path, owner, _ = staged(tmp_path)
    with connection(path, owner) as db:
        with (
            pytest.raises(sqlite3.OperationalError, match="Could not decode"),
            atomic(db, write=True),
        ):
            db.execute("SELECT CAST(X'ff' AS TEXT)").fetchone()
        assert not db.in_transaction
