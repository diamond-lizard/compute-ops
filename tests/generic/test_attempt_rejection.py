#!/usr/bin/env python3
# Check create retry evidence and refusal handling with make pytest.
"""No automatic create repeats after uncertainty or a terminated retry wait."""

from dataclasses import replace
from pathlib import Path

import pytest
from attempt_support import COMPUTE, FRESH, INSTANCE, POLICY, VOLUME, prepared
from state_support import ACCOUNT, new_id, observed, staged

from vast_engine.state.attempts import (
    AttemptStatus,
    mark_unclear,
    read_attempt,
)
from vast_engine.state.database import change, snapshot
from vast_engine.state.dispatch import start_rental
from vast_engine.state.rejections import Rejection, reject
from vast_engine.state.rental import Rental
from vast_engine.state.retry import retry_wait
from vast_engine.state.schema import StateError
from vast_engine.state.terms import Quote
from vast_engine.state.unresolved_attempts import unresolved


@pytest.mark.parametrize(("policy", "quote"), [(POLICY, INSTANCE), (FRESH, VOLUME)])
def test_rate_rejection_consumes_a_try_and_requires_new_identity(
    tmp_path: Path,
    policy: Rental,
    quote: Quote,
) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 1)
    with change(path, owner, observed(path), ACCOUNT) as db:
        window = reject(db, ACCOUNT, old.attempt_id, Rejection.RATE_LIMIT, 2)
    assert window is not None
    with change(path, owner, observed(path), ACCOUNT) as db:
        new = retry_wait(db, ACCOUNT, old.attempt_id, (window, prepared(quote)), 3)
    assert new is not None
    assert new.op_id == old.op_id
    assert new.label != old.label
    assert new.quote == old.quote
    with change(path, owner, observed(path), ACCOUNT) as db:
        assert reject(db, ACCOUNT, new.attempt_id, Rejection.RATE_LIMIT, 4) is None
    with snapshot(path) as db:
        assert read_attempt(db, old.attempt_id).status is AttemptStatus.ABANDONED
        assert read_attempt(db, new.attempt_id).status is AttemptStatus.ABANDONED
        assert not unresolved(db)
    with change(path, owner, observed(path), ACCOUNT) as db:
        fresh = start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 5)
        assert fresh.op_id != old.op_id


@pytest.mark.parametrize(
    "new_quote",
    [
        None,
        replace(INSTANCE, handle="substitute"),
        replace(INSTANCE, terms=replace(COMPUTE, outbound=COMPUTE.inbound)),
    ],
)
def test_interrupted_or_changed_quote_closes_the_retry_window(
    tmp_path: Path,
    new_quote: Quote | None,
) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    with change(path, owner, observed(path), ACCOUNT) as db:
        window = reject(db, ACCOUNT, old.attempt_id, Rejection.RATE_LIMIT, 2)
    assert window is not None
    continuation = (window, prepared(new_quote)) if new_quote is not None else None
    with change(path, owner, observed(path), ACCOUNT) as db:
        assert retry_wait(db, ACCOUNT, old.attempt_id, continuation, 3) is None
    with (
        pytest.raises(StateError, match="No current"),
        change(path, owner, observed(path), ACCOUNT) as db,
    ):
        retry_wait(db, ACCOUNT, old.attempt_id, (window, prepared(INSTANCE)), 4)
    with snapshot(path) as db:
        assert not unresolved(db)
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (1,)


def test_lost_reply_cannot_be_reclassified_as_a_rejection(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        old = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    with change(path, owner, observed(path), ACCOUNT) as db:
        mark_unclear(db, ACCOUNT, old.attempt_id, 2)
    with (
        pytest.raises(StateError, match="unconfirmed"),
        change(path, owner, observed(path), ACCOUNT) as db,
    ):
        reject(db, ACCOUNT, old.attempt_id, Rejection.RATE_LIMIT, 3)
    with snapshot(path) as db:
        assert unresolved(db) == (old.attempt_id,)
