#!/usr/bin/env python3
# Check a candidate another attempt is confirmed with stops counting, make pytest.
"""A release leaves such a candidate unread and the label lookup still decides."""

from typing import TYPE_CHECKING

import pytest
from candidate_claim_support import owner_of_77, pending_with_77, stored
from candidate_release_support import NONE
from create_attempt_support import Lookup
from creation_support import started
from settle_attempt_support import FakeLookup, Operator, access_to, status
from settle_run_support import run
from state_fixtures import viewed

from compute_ops.core.original_observation import observe_original
from compute_ops.core.settlement_refusals import LiveMatchError, UnverifiedAbsenceError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.candidates import owned_elsewhere
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import ExactMatch, Inconclusive

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site
    from state_fixtures import Bound


@pytest.mark.parametrize("archived", [False, True])
def test_a_claimed_candidate_is_released_unread(
    installed_site: Site, *, archived: bool
) -> None:
    owner_of_77(installed_site, archived=archived)
    bound = installed_site.bound
    attempt = pending_with_77(bound.root)
    access, _ = access_to(bound)
    lookup = FakeLookup([NONE], held=[ExactMatch("other")])
    assert observe_original(bound.root, attempt, Lookup([NONE])) == NONE
    run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert lookup.reads == []
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED
    assert stored(bound.root, attempt.attempt_id).candidate_id == "77"


@pytest.mark.parametrize(
    ("listing", "refusal"),
    [
        (Inconclusive.FAILED_READ, UnverifiedAbsenceError),
        (ExactMatch(ResourceId("vast", "99")), LiveMatchError),
    ],
)
def test_the_label_lookup_must_still_be_satisfied(
    installed_site: Site,
    listing: Inconclusive | ExactMatch[ResourceId],
    refusal: type[Exception],
) -> None:
    owner_of_77(installed_site)
    bound = installed_site.bound
    attempt = pending_with_77(bound.root)
    access, _ = access_to(bound)
    lookup = FakeLookup([listing])
    with pytest.raises(refusal):
        run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert lookup.reads == []
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_an_attempts_own_confirmation_does_not_claim_it(installed_bound: Bound) -> None:
    with started(installed_bound) as rental:
        rental.unclear("77")
        rental.confirm("77")
    attempt = stored(installed_bound.root, rental.attempt.attempt_id)
    assert (attempt.candidate_id, attempt.candidate_claimed) == ("77", False)


def test_only_a_confirmed_attempt_of_this_provider_and_kind_claims(
    installed_site: Site,
) -> None:
    other = owner_of_77(installed_site)
    with viewed(installed_site.bound.root) as db:
        assert owned_elsewhere(db, "0" * 32, "vast", "instance", "77")
        assert not owned_elsewhere(db, other, "vast", "instance", "77")
        assert not owned_elsewhere(db, "0" * 32, "another", "instance", "77")
        assert not owned_elsewhere(db, "0" * 32, "vast", "volume", "77")


def test_an_unconfirmed_attempt_does_not_claim(installed_bound: Bound) -> None:
    first = pending_with_77(installed_bound.root)
    access, _ = access_to(installed_bound)
    run(access, FakeLookup([NONE]), first.attempt_id, Operator().confirmation())
    second = pending_with_77(installed_bound.root)
    assert not second.candidate_claimed
