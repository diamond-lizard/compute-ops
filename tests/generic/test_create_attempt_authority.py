#!/usr/bin/env python3
# Check one begun rental can send its dispatch once and never again, with make pytest.
"""Restarts, copies, interrupts and settled attempts never regain authority."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup, Sender, waiting
from creation_support import started, status_of

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created
from compute_ops.core.rental_run import RentalRun
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from collections.abc import Callable

    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt

OK = ResourceId("vast", "9")


def _rebuilt(run: RentalRun) -> RentalRun:
    return RentalRun(run.owner, run.proof, run.clock, run.attempt)


@pytest.mark.parametrize("make", [_rebuilt, replace], ids=["rebuilt", "replaced"])
def test_a_reconstructed_run_cannot_send_but_the_original_can(
    installed_bound: Bound, make: Callable[[RentalRun], RentalRun]
) -> None:
    sender = Sender([OK])
    with started(installed_bound) as run:
        with pytest.raises(StateError):
            create_attempt(make(run), sender, Lookup([]), waiting()[0])
        assert sender.attempts == []
        status = status_of(installed_bound, run.attempt.attempt_id)
        outcome = create_attempt(run, sender, Lookup([]), waiting()[0])
    assert status is AttemptStatus.UNCONFIRMED
    assert isinstance(outcome, Created)


def test_a_send_that_calls_back_in_cannot_send_twice(installed_bound: Bound) -> None:
    sent: list[Attempt] = []
    with started(installed_bound) as run:

        def send(attempt: Attempt, /) -> ResourceId:
            sent.append(attempt)
            create_attempt(run, send, Lookup([]), waiting()[0])
            return OK

        with pytest.raises(StateError):
            create_attempt(run, send, Lookup([]), waiting()[0])
        status = status_of(installed_bound, run.attempt.attempt_id)
    assert (len(sent), status) == (1, AttemptStatus.UNCLEAR)


def test_an_interrupted_send_keeps_the_charge_and_cannot_be_retried(
    installed_bound: Bound,
) -> None:
    sender = Sender([KeyboardInterrupt()])
    with started(installed_bound) as run:
        with pytest.raises(KeyboardInterrupt):
            create_attempt(run, sender, Lookup([]), waiting()[0])
        status = status_of(installed_bound, run.attempt.attempt_id)
        with pytest.raises(StateError):
            create_attempt(run, sender, Lookup([]), waiting()[0])
    assert (len(sender.attempts), status) == (1, AttemptStatus.UNCLEAR)


def test_a_spent_grant_sends_nothing_and_leaves_the_intent_durable(
    installed_bound: Bound,
) -> None:
    sender = Sender([OK])
    with started(installed_bound) as run:
        assert run.grant.spend(run.attempt.attempt_id)
        with pytest.raises(StateError):
            create_attempt(run, sender, Lookup([]), waiting()[0])
        status = status_of(installed_bound, run.attempt.attempt_id)
    assert (sender.attempts, status) == ([], AttemptStatus.UNCONFIRMED)


def test_an_attempt_already_settled_in_state_is_refused(installed_bound: Bound) -> None:
    sender = Sender([OK])
    with started(installed_bound) as run:
        run.unclear()
        with pytest.raises(StateError, match="stale"):
            create_attempt(run, sender, Lookup([]), waiting()[0])
    assert sender.attempts == []
