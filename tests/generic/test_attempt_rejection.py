#!/usr/bin/env python3
# Check create retry evidence and refusal handling with make pytest.
"""No automatic create repeats after uncertainty or a terminated retry wait."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import COMPUTE, FRESH, INSTANCE, POLICY, VOLUME, prepared
from state_support import ACCOUNT, new_id, observed, staged

from compute_ops.core.state.attempts import (
    AttemptStatus,
    read_attempt,
)
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.retry import retry_wait
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.terms import Quote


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
