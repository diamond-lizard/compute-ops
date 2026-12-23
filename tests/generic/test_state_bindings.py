#!/usr/bin/env python3
# Exercise stable account identity and proof requirements with make pytest.
"""Verify account authority independently of credentials and local file names."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from state_support import ACCOUNT, SECOND, PrivateWriter, observed, staged

from compute_ops.core.state.bindings import account_id, bind, verify_account
from compute_ops.core.state.database import change, initialize, snapshot
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_no_file_without_verification_or_ownership(tmp_path: Path) -> None:
    path = tmp_path / "state.sqlite"
    with pytest.raises(StateError, match="could not be shown"):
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
    with (
        pytest.raises(StateError, match="could not be shown"),
        change(path, owner, first, None),
    ):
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


def test_invalid_proof_values_are_not_coerced() -> None:
    with pytest.raises(TypeError, match="integer"):
        replace(ACCOUNT, verified_at=True)
    with pytest.raises(ValueError, match="nonnegative"):
        replace(ACCOUNT, verified_at=-1)
    with pytest.raises(ValueError, match="nonempty"):
        replace(ACCOUNT, account_id="")
