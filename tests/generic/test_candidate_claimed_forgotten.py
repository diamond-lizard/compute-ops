#!/usr/bin/env python3
# Check a forgotten, never seen instance still claims its ID from a candidate.
"""Real state; only provider answers and the operator are scripted."""

from typing import TYPE_CHECKING

from candidate_claim_support import owner_of_77, pending_with_77
from candidate_release_support import NONE
from settle_attempt_support import FakeLookup, Operator, access_to, status
from settle_run_support import run
from sighting_support import seen_ids, unseen

from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.provider_observation import ExactMatch

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_it_no_longer_counts_and_the_other_attempt_is_released(
    installed_site: Site,
) -> None:
    owner_of_77(installed_site, unseen=True)
    bound = installed_site.bound
    assert (unseen(bound.root), seen_ids(bound.root)) == ([], [])
    attempt = pending_with_77(bound.root)
    assert attempt.candidate_claimed
    access, _ = access_to(bound)
    lookup = FakeLookup([NONE], held=[ExactMatch("other")])
    run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert lookup.reads == []
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED
