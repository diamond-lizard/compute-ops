#!/usr/bin/env python3
# Check a lost create reply is only looked up, never resent, with make pytest.
"""Negative, inconclusive, late and exact results stay distinct and durable."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, POLICY
from create_attempt_support import LOST, Lookup, Sender, exact, waiting
from creation_support import started, status_of
from state_fixtures import viewed

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created, Unresolved
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.resources import Provenance
from compute_ops.core.state.schema import StateError
from compute_ops.core.unidentified_reply import Unidentified
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    Inconclusive,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from create_attempt_support import Reply, Seen
    from state_fixtures import Bound

    from compute_ops.core.create_attempt_types import CreateOutcome
    from compute_ops.core.state.rental import Rental


def _run(
    bound: Bound, script: list[Seen], reply: Reply = LOST, policy: Rental = POLICY
) -> tuple[CreateOutcome, Lookup, AttemptStatus]:
    sender, lookup = Sender([reply]), Lookup(script)
    with started(bound, policy) as run:
        outcome = create_attempt(run, sender, lookup, waiting()[0])
        status = status_of(bound, run.attempt.attempt_id)
        with pytest.raises(StateError):
            create_attempt(run, sender, lookup, waiting()[0])
    assert len(sender.attempts) == 1
    return outcome, lookup, status


def test_a_wholly_negative_wait_is_paced_and_stays_unclear(
    installed_bound: Bound,
) -> None:
    outcome, lookup, status = _run(installed_bound, [CompleteNegative()])
    with viewed(installed_bound.root) as db:
        (attempt_id,) = db.execute("SELECT attempt_id FROM attempt").fetchone()
    assert outcome == Unresolved(CompleteNegative(), attempt_id)
    assert status is AttemptStatus.UNCLEAR
    assert len(lookup.calls) == 6


@pytest.mark.parametrize(
    "script",
    [
        [Inconclusive.AMBIGUOUS_MATCH],
        [CompleteNegative(), Inconclusive.FAILED_READ],
        [exact("5", "someone_else_" + "0" * 32)],
    ],
)
def test_nothing_undecided_is_ever_a_negative_or_a_match(
    installed_bound: Bound, script: list[Seen]
) -> None:
    outcome, _, status = _run(installed_bound, script)
    assert isinstance(outcome, Unresolved)
    assert isinstance(outcome.observation, Inconclusive)
    assert status is AttemptStatus.UNCLEAR
    with viewed(installed_bound.root) as db:
        assert db.execute("SELECT count(*) FROM resource").fetchone()[0] == 0


@pytest.mark.parametrize("policy", [POLICY, FRESH], ids=["instance", "volume"])
def test_a_late_exact_match_is_recorded_with_rental_provenance(
    installed_bound: Bound, policy: Rental
) -> None:
    reply = Unidentified() if policy is FRESH else LOST
    script = [CompleteNegative(), exact("4242")]
    outcome, lookup, status = _run(installed_bound, script, reply, policy)
    assert isinstance(outcome, Created)
    assert outcome.by_lookup
    assert outcome.resource.provenance is Provenance.RENTAL
    assert outcome.resource.target.identity.native_id == "4242"
    assert (status, len(lookup.calls)) == (AttemptStatus.CONFIRMED, 2)
