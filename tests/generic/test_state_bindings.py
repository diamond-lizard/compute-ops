#!/usr/bin/env python3
# Exercise stable account identity and proof requirements with make pytest.
"""Verify account authority independently of credentials and local file names."""

import sqlite3
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest
from state_support import ACCOUNT, SECOND, PrivateWriter, observed, staged

from vast_engine.state.bindings import account_id, bind, verify_account
from vast_engine.state.connections import connection
from vast_engine.state.database import change, initialize, snapshot
from vast_engine.state.schema import StateError, create_schema


def test_no_file_without_verification_or_ownership(tmp_path: Path) -> None:
    path = tmp_path / "state.sqlite"
    with pytest.raises(StateError, match="Verify"):
        initialize(path, PrivateWriter(tmp_path), None)
    with pytest.raises(PermissionError, match="Wrong writer"):
        initialize(path, PrivateWriter(tmp_path / "other"), ACCOUNT)
    assert not path.exists()


def test_same_account_with_new_proof_is_idempotent(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    rotated = replace(ACCOUNT, verified_at=ACCOUNT.verified_at + 1)
    with change(path, owner, first, rotated) as db:
        verify_account(db, rotated)
        assert account_id(db, ACCOUNT.provider) == ACCOUNT.account_id
    assert observed(path) == first


def test_changed_and_unverified_accounts_block_writes(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    wrong = replace(ACCOUNT, account_id="1:owner")
    with pytest.raises(StateError, match="mismatch"), change(path, owner, first, wrong):
        pytest.fail("wrong account admitted")
    with pytest.raises(StateError, match="Verify"), change(path, owner, first, None):
        pytest.fail("unverified account admitted")
    assert observed(path) == first
    with snapshot(path) as db:
        verify_account(db, ACCOUNT)
        assert account_id(db, SECOND.provider) is None


def test_rebinding_does_not_erase_an_existing_identity(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with (
        pytest.raises(StateError, match="mismatch"),
        change(path, owner, first, SECOND) as db,
    ):
        bind(db, replace(ACCOUNT, account_id="different"))
    with snapshot(path) as db:
        assert account_id(db, SECOND.provider) is None
        verify_account(db, ACCOUNT)
    assert observed(path) == first


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM binding",
        "UPDATE binding SET account_id = 'another'",
        "INSERT OR REPLACE INTO binding VALUES ('vast', 'another', 1)",
        "DELETE FROM installation",
    ],
)
def test_sql_cannot_discard_the_binding(tmp_path: Path, statement: str) -> None:
    path, owner, first = staged(tmp_path)
    with (
        pytest.raises(sqlite3.IntegrityError),
        change(path, owner, first, ACCOUNT) as db,
    ):
        db.execute(statement)
    assert observed(path) == first


def test_invalid_proof_values_are_not_coerced() -> None:
    with pytest.raises(TypeError, match="integer"):
        replace(ACCOUNT, verified_at=True)
    with pytest.raises(ValueError, match="nonnegative"):
        replace(ACCOUNT, verified_at=-1)
    with pytest.raises(ValueError, match="nonempty"):
        replace(ACCOUNT, account_id="")


def test_missing_primary_account_is_rejected_by_foreign_key(tmp_path: Path) -> None:
    path = tmp_path / "staged.sqlite"
    with connection(path, PrivateWriter(tmp_path), create=True) as db:
        create_schema(db)
        sql = "INSERT INTO installation VALUES (1, ?, 1, 'unknown')"
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            db.execute(sql, (uuid4().hex,))
