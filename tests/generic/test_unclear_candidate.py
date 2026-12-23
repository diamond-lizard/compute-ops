#!/usr/bin/env python3
# Check how a candidate is saved and identified after a damaged reply, with make pytest.
"""Only the attempt's exact label, read by ID or listed, identifies the candidate."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup, Sender, count, exact, waiting
from creation_support import started
from unsaved_create_support import saved as stored

from compute_ops.core.candidate_evidence import CandidateStands
from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created, Unresolved
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from candidate_support import Held
    from state_fixtures import Bound

    from compute_ops.providers.base.identity import ResourceKind

FACTS = ProviderFailure(FailureCause.UNREADABLE_RESPONSE, candidate_id="77")
DAMAGED = ProviderCallError(FACTS, "scripted damaged reply")
NONE = CompleteNegative()


def test_the_candidate_is_durable_before_the_first_read(installed_bound: Bound) -> None:
    saved: list[tuple[AttemptStatus, str | None]] = []
    with started(installed_bound) as run:

        def seen(_kind: ResourceKind, _label: str) -> CompleteNegative:
            now = stored(installed_bound, run.attempt.attempt_id)
            saved.append((now.status, now.candidate_id))
            return NONE

        lookup = Lookup([seen])
        outcome = create_attempt(run, Sender([DAMAGED]), lookup, waiting()[0])
        run.unclear("88")
        kept = stored(installed_bound, run.attempt.attempt_id).candidate_id
        sent = run.attempt.attempt_id
    assert saved[0] == (AttemptStatus.UNCLEAR, "77")
    assert kept == "77"
    assert outcome == Unresolved(NONE, sent)
    assert lookup.reads[0][1] == "77"


def test_a_candidate_showing_the_exact_label_is_adopted(installed_bound: Bound) -> None:
    with started(installed_bound) as run:
        held: list[Held] = [ExactMatch(run.attempt.label)]
        lookup = Lookup([NONE], held=held)
        outcome = create_attempt(run, Sender([DAMAGED]), lookup, waiting()[0])
    assert isinstance(outcome, Created)
    assert outcome.resource.target.identity.native_id == "77"


@pytest.mark.parametrize(
    ("held", "said"),
    [
        (ExactMatch("other"), "is live with a different label"),
        (ExactMatch(None), "is live with no label"),
        (Inconclusive.FAILED_READ, "could not be read"),
    ],
)
def test_any_other_candidate_read_stays_unresolved(
    installed_bound: Bound, held: Held, said: str
) -> None:
    lookup = Lookup([NONE], held=[held])
    with started(installed_bound) as run:
        outcome = create_attempt(run, Sender([DAMAGED]), lookup, waiting()[0])
    assert isinstance(outcome, Unresolved)
    assert isinstance(outcome.observation, CandidateStands)
    assert f"instance vast:77 {said}" in outcome.observation.describe()
    assert count(installed_bound, "resource") == 0


def test_a_different_listed_instance_names_both(installed_bound: Bound) -> None:
    with started(installed_bound) as run:
        lookup = Lookup([exact("99")])
        outcome = create_attempt(run, Sender([DAMAGED]), lookup, waiting()[0])
    assert isinstance(outcome, Unresolved)
    assert isinstance(outcome.observation, CandidateStands)
    text = outcome.observation.describe()
    assert "vast:77" in text
    assert "vast:99" in text
    assert count(installed_bound, "resource") == 0
