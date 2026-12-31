#!/usr/bin/env python3
# Check durable uncertainty before provider dispatch with make pytest.
"""The SQLite boundary must preserve each potentially billable request."""

import sqlite3
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from attempt_support import FRESH, INSTANCE, POLICY, VOLUME, prepared
from state_support import ACCOUNT, SECOND, new_id, observed, staged

from compute_ops.core.state.attempts import (
    AttemptStatus,
    mark_unclear,
    read_attempt,
)
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import record_dispatch, start_rental
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote


@pytest.mark.parametrize(("policy", "quote"), [(POLICY, INSTANCE), (FRESH, VOLUME)])
def test_unsent_and_ambiguous_attempts_both_block_new_spend(
    tmp_path: Path, policy: Rental, quote: Quote
) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        sent = start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 5)
    assert UUID(hex=sent.attempt_id).version == 4
    assert (len(sent.label), sent.label) == (20, f"compute_ops_{sent.attempt_id[-8:]}")
    for status in (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR):
        current = observed(path)
        with snapshot(path) as db:
            assert unresolved(db) == (sent.attempt_id,)
            assert read_attempt(db, sent.attempt_id).status == status
        with (
            pytest.raises(StateError, match="outstanding"),
            change(path, owner, current, SECOND) as db,
        ):
            start_rental(new_id(db), SECOND, POLICY, prepared(INSTANCE), 6)
        with change(path, owner, current, ACCOUNT) as db:
            mark_unclear(db, ACCOUNT, sent.attempt_id, 7)
    assert observed(path).revision == 3


@pytest.mark.parametrize(("policy", "quote"), [(POLICY, VOLUME), (FRESH, INSTANCE)])
def test_invalid_first_dispatch_does_not_strand_a_rental(
    tmp_path: Path, policy: Rental, quote: Quote
) -> None:
    path, owner, first = staged(tmp_path)
    with (
        pytest.raises(StateError, match="fresh volume"),
        change(path, owner, first, ACCOUNT) as db,
    ):
        start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 5)
    with snapshot(path) as db:
        assert db.execute("SELECT * FROM operation").fetchall() == []


def test_unsettled_attempt_cannot_lose_accepted_terms(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 5)
    current = observed(path)
    with (
        pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"),
        change(path, owner, current, ACCOUNT) as db,
    ):
        db.execute("DELETE FROM instance_terms")
    assert current == observed(path)
    with snapshot(path) as db:
        assert read_attempt(db, old.attempt_id).quote == INSTANCE


@pytest.mark.parametrize("prefix", ["", "bad:prefix", "x" * 12])
def test_prefix_must_fit_a_complete_label(prefix: str) -> None:
    with pytest.raises(ValueError, match="prefix"):
        replace(POLICY, prefix=prefix)


@pytest.mark.parametrize(("policy", "quote"), [(POLICY, INSTANCE), (FRESH, VOLUME)])
def test_one_send_per_kind(tmp_path: Path, policy: Rental, quote: Quote) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 1)
        with pytest.raises(sqlite3.IntegrityError):
            record_dispatch(OperationIds(db, old.op_id), ACCOUNT, prepared(quote), 2)
    with snapshot(path) as db:
        assert unresolved(db) == (old.attempt_id,)
