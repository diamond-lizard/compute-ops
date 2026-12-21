#!/usr/bin/env python3
# Check only a proven rate rejection can continue, and only rechecked, with make pytest.
"""A fresh dispatch is durable before it is sent; anything else is never resent."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, INSTANCE, POLICY, VOLUME, prepared
from create_attempt_support import LIMITED, OK, Lookup, Sender, count, failed, waiting
from creation_support import started, status_of
from state_fixtures import viewed

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import (
    Created,
    RateWindow,
    Refused,
    Unresolved,
)
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.provider_observation import CompleteNegative

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from collections.abc import Callable

    from state_fixtures import Bound

    from compute_ops.core.state.creation_request import CreateRequest
    from compute_ops.core.state.rental import Rental


def test_a_rate_window_without_a_recheck_is_only_reported(
    installed_bound: Bound,
) -> None:
    sender = Sender([LIMITED])
    with started(installed_bound) as run:
        outcome = create_attempt(run, sender, Lookup([]), waiting()[0])
        with pytest.raises(StateError):
            create_attempt(run, sender, Lookup([]), waiting()[0])
        first = run.attempt.attempt_id
    assert isinstance(outcome, RateWindow)
    assert status_of(installed_bound, first) is AttemptStatus.ABANDONED
    assert (len(sender.attempts), count(installed_bound, "attempt")) == (1, 1)
    with viewed(installed_bound.root) as db:
        assert db.execute("SELECT stage FROM operation").fetchone()[0] == "retry_wait"


@pytest.mark.parametrize("policy", [POLICY, FRESH], ids=["instance", "volume"])
def test_a_rechecked_continuation_sends_a_fresh_attempt_for_the_same_quote(
    installed_bound: Bound, policy: Rental
) -> None:
    quote = VOLUME if policy is FRESH else INSTANCE
    sender = Sender([LIMITED, OK])
    with started(installed_bound, policy) as run:
        first = run.attempt
        outcome = create_attempt(
            run, sender, Lookup([]), waiting()[0], lambda: prepared(quote)
        )
    old, new = sender.attempts
    assert isinstance(outcome, Created)
    assert old == first
    assert new.quote == first.quote == quote
    assert (new.attempt_id, new.label) != (old.attempt_id, old.label)
    assert status_of(installed_bound, old.attempt_id) is AttemptStatus.ABANDONED
    assert status_of(installed_bound, new.attempt_id) is AttemptStatus.CONFIRMED


@pytest.mark.parametrize(
    "recheck",
    [lambda: None, lambda: prepared(replace(INSTANCE, handle="offer:002"))],
    ids=["declined", "changed-terms"],
)
def test_a_declined_or_changed_recheck_sends_nothing_more(
    installed_bound: Bound, recheck: Callable[[], CreateRequest | None]
) -> None:
    sender = Sender([LIMITED, OK])
    with started(installed_bound) as run:
        outcome = create_attempt(run, sender, Lookup([]), waiting()[0], recheck)
    assert outcome == Refused(LIMITED.failure)
    assert (len(sender.attempts), count(installed_bound, "attempt")) == (1, 1)


def test_an_unproven_rate_limit_is_unclear_and_never_rechecked(
    installed_bound: Bound,
) -> None:
    def recheck() -> CreateRequest:
        raise AssertionError

    sender = Sender([failed(FailureCause.RATE_LIMIT), OK])
    with started(installed_bound) as run:
        lookup = Lookup([CompleteNegative()])
        outcome = create_attempt(run, sender, lookup, waiting()[0], recheck)
    assert isinstance(outcome, Unresolved)
    assert len(sender.attempts) == 1
