#!/usr/bin/env python3
# Check initialization, version compatibility and refusal to repair with make pytest.
"""Validate real SQLite catalogs and rollback on disposable state only."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest
from state_support import ACCOUNT, SECOND, PrivateWriter, observed, staged

from compute_ops.core.state import database
from compute_ops.core.state.bindings import bind
from compute_ops.core.state.connections import connection
from compute_ops.core.state.schema import SCHEMA_VERSION, StateError, create_schema
from compute_ops.core.state.transactions import atomic

if TYPE_CHECKING:
    from pathlib import Path

_OLD, _NOW, _NEW = SCHEMA_VERSION - 1, SCHEMA_VERSION, SCHEMA_VERSION + 1
_SET, _BAD = "PRAGMA user_version = ", "catalog.* backup, choose .* new state directory"


def test_first_installation_is_bound_and_exclusive(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    assert path.is_file()
    assert UUID(hex=first.installation_id).version == 4
    assert first.revision == 1
    with pytest.raises(FileExistsError):
        database.initialize(path, owner, SECOND)
    assert observed(path) == first
    with database.snapshot(path) as db:
        database.verify_integrity(db)
        assert db.execute("PRAGMA user_version").fetchone() == (SCHEMA_VERSION,)
        primary = db.execute("SELECT primary_provider FROM installation").fetchone()
        assert primary == (ACCOUNT.provider,)


def test_ddl_failure_rolls_back_header_and_schema(tmp_path: Path) -> None:
    path = tmp_path / "failed.sqlite"
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        db.execute("CREATE TABLE installation (existing INTEGER)")
        with pytest.raises(sqlite3.OperationalError), atomic(db, write=True):
            create_schema(db)
        assert db.execute("PRAGMA application_id").fetchone() == (0,)
        assert db.execute("PRAGMA user_version").fetchone() == (0,)
        names = db.execute("SELECT name FROM sqlite_schema").fetchall()
        assert names == [("installation",)]


@pytest.mark.parametrize(
    ("alteration", "diagnostic"),
    [
        ("PRAGMA application_id = 42", "Not a provisioning database"),
        ("PRAGMA user_version = 0", "Older"),
        ("PRAGMA user_version = 2", "Older state schema 2; .* using the release"),
        (f"{_SET}{_OLD}", f"Older state schema {_OLD}; .* cannot upgrade it"),
        (f"{_SET}{_NEW}", f"Newer state schema {_NEW} > {_NOW}; use newer software"),
        ("DROP TABLE installation", _BAD),
        ("ALTER TABLE binding ADD COLUMN unexpected TEXT", _BAD),
        ("PRAGMA journal_mode = DELETE", "WAL required"),
    ],
)
def test_incompatible_state_is_never_upgraded_on_open(
    tmp_path: Path, alteration: str, diagnostic: str
) -> None:
    path, owner, first = staged(tmp_path)
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        db.execute(alteration).fetchall()
    with pytest.raises(StateError, match=diagnostic):
        observed(path)
    with (
        pytest.raises(StateError, match=diagnostic),
        database.change(path, owner, first, ACCOUNT),
    ):
        pytest.fail("writer accepted incompatible state")
    with pytest.raises(StateError, match=diagnostic):
        observed(path)


@pytest.mark.parametrize("missing", ["singleton", "binding"])
def test_matching_catalog_without_an_installation_is_invalid(
    tmp_path: Path, missing: str
) -> None:
    path = tmp_path / "partial.sqlite"
    with connection(path, PrivateWriter(tmp_path), create=True) as db:
        create_schema(db)
        if missing == "binding":
            db.execute("PRAGMA foreign_keys = OFF")
            db.execute(
                "INSERT INTO installation VALUES (1, ?, 1, 'vast')",
                (uuid4().hex,),
            )
        else:
            bind(db, ACCOUNT)
    with pytest.raises(StateError, match="Missing installation"):
        observed(path)
