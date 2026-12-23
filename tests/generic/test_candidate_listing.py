#!/usr/bin/env python3
# Check a stored candidate beside unlabelled or undecided listings, with make pytest.
"""The candidate's exact label identifies it; an undecided listing still names it."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup, Sender, waiting
from creation_support import started

from compute_ops.core.candidate_evidence import CandidateStands
from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created, Unresolved
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from candidate_support import Held
    from state_fixtures import Bound

FACTS = ProviderFailure(FailureCause.UNREADABLE_RESPONSE, candidate_id="77")
DAMAGED = ProviderCallError(FACTS, "scripted damaged reply")
BLANK = Unlabelled(("8",))


def test_unlabelled_rows_with_an_absent_candidate_are_named(
    installed_bound: Bound,
) -> None:
    lookup = Lookup([BLANK])
    with started(installed_bound) as run:
        outcome = create_attempt(run, Sender([DAMAGED]), lookup, waiting()[0])
    assert isinstance(outcome, Unresolved)
    assert outcome.observation == BLANK
    assert lookup.reads


def test_unlabelled_rows_do_not_hide_a_labelled_candidate(
    installed_bound: Bound,
) -> None:
    with started(installed_bound) as run:
        held: list[Held] = [ExactMatch(run.attempt.label)]
        lookup = Lookup([BLANK], held=held)
        outcome = create_attempt(run, Sender([DAMAGED]), lookup, waiting()[0])
    assert isinstance(outcome, Created)
    assert outcome.resource.target.identity.native_id == "77"


@pytest.mark.parametrize(
    ("listings", "reads"),
    [
        ([CompleteNegative(), Inconclusive.FAILED_READ], 1),
        ([Inconclusive.FAILED_READ, CompleteNegative()], 5),
    ],
    ids=["read-then-unread", "unread-then-read"],
)
def test_a_read_candidate_outranks_an_unread_one(
    installed_bound: Bound,
    listings: list[CompleteNegative | Inconclusive],
    reads: int,
) -> None:
    lookup = Lookup(listings, held=[ExactMatch("other")])
    with started(installed_bound) as run:
        outcome = create_attempt(run, Sender([DAMAGED]), lookup, waiting()[0])
    assert (len(lookup.calls), len(lookup.reads)) == (6, reads)
    assert isinstance(outcome, Unresolved)
    assert isinstance(outcome.observation, CandidateStands)
    said = outcome.observation.describe()
    assert "vast:77 is live with a different label" in said
    assert "was not read" not in said


@pytest.mark.parametrize(
    "listing", [Inconclusive.FAILED_READ, Inconclusive.INCOMPLETE_INVENTORY]
)
def test_an_undecided_listing_names_the_candidate_without_reading_it(
    installed_bound: Bound, listing: Inconclusive
) -> None:
    lookup = Lookup([listing])
    with started(installed_bound) as run:
        outcome = create_attempt(run, Sender([DAMAGED]), lookup, waiting()[0])
    assert isinstance(outcome, Unresolved)
    assert isinstance(outcome.observation, CandidateStands)
    assert "instance vast:77 was not read" in outcome.observation.describe()
    assert lookup.reads == []
