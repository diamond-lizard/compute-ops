#!/usr/bin/env python3
# Check a live create is recorded first, then confirmed or refused, with make pytest.
"""Durable intent precedes the send; a proven refusal leaves no resource."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, POLICY
from create_attempt_support import Lookup, Sender, failed, waiting
from creation_support import started, status_of
from state_fixtures import viewed

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created, Refused
from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.core.state.resources import Provenance, Target
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import FailureCause

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.rental import Rental


@pytest.mark.parametrize("policy", [POLICY, FRESH], ids=["instance", "volume"])
def test_a_returned_id_is_recorded_exactly_once(
    installed_bound: Bound, policy: Rental
) -> None:
    sender, lookup = Sender([ResourceId("vast", "77")]), Lookup([])
    with started(installed_bound, policy) as run:
        first = run.attempt
        outcome = create_attempt(run, sender, lookup, waiting()[0])
        with pytest.raises(StateError):
            create_attempt(run, sender, lookup, waiting()[0])
    target = Target(ResourceId("vast", "77"), first.quote.kind, first.label)
    assert isinstance(outcome, Created)
    assert not outcome.by_lookup
    assert outcome.resource.target == target
    assert outcome.resource.provenance is Provenance.RENTAL
    assert sender.attempts == [first]
    assert lookup.calls == []
    assert status_of(installed_bound, first.attempt_id) is AttemptStatus.CONFIRMED


def test_the_terms_are_durable_before_anything_is_sent(installed_bound: Bound) -> None:
    durable: list[Attempt] = []

    def send(attempt: Attempt, /) -> ResourceId:
        with viewed(installed_bound.root) as db:
            durable.append(read_attempt(db, attempt.attempt_id))
        return ResourceId("vast", "78")

    with started(installed_bound) as run:
        create_attempt(run, send, Lookup([]), waiting()[0])
        sent = run.attempt
    assert durable == [sent]
    assert durable[0].status is AttemptStatus.UNCONFIRMED


def test_a_proven_refusal_closes_the_attempt_without_a_lookup(
    installed_bound: Bound,
) -> None:
    refusal = failed(FailureCause.OTHER, proven=True)
    sender, lookup = Sender([refusal]), Lookup([])
    with started(installed_bound) as run:
        outcome = create_attempt(run, sender, lookup, waiting()[0])
        attempt_id = run.attempt.attempt_id
        with pytest.raises(StateError):
            create_attempt(run, sender, lookup, waiting()[0])
    assert outcome == Refused(refusal.failure)
    assert status_of(installed_bound, attempt_id) is AttemptStatus.ABANDONED
    assert (len(sender.attempts), lookup.calls) == (1, [])
