#!/usr/bin/env python3
# Check the create wait and retry choice skip a claimed candidate, make pytest.
"""Both see a confirmed ID elsewhere as settled and never read that instance."""

from typing import TYPE_CHECKING

from candidate_claim_support import owner_of_77, pending_with_77
from candidate_release_support import NONE
from create_attempt_support import Lookup, Sender, exact, waiting
from creation_support import started
from destroy_resume_support import KindPort
from rental_recovery_support import drive, failed, original
from retry_quit_support import Scene, released
from settle_attempt_support import FakeLookup, Operator
from state_fixtures import viewed

from compute_ops.core.candidate_evidence import CandidateStands
from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Unresolved
from compute_ops.core.deletion_port import Sent
from compute_ops.core.original_observation import observe_original
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site
    from state_fixtures import Bound


def test_an_exact_match_is_still_weighed_against_a_claimed_candidate(
    installed_site: Site,
) -> None:
    owner_of_77(installed_site)
    attempt = pending_with_77(installed_site.bound.root)
    lookup = Lookup([exact("77")])
    found = observe_original(attempt, lookup)
    assert isinstance(found, ExactMatch)
    assert found.value.identity == ResourceId("vast", "77")
    other = observe_original(attempt, Lookup([exact("99")]))
    assert isinstance(other, CandidateStands)
    assert other.contradicted
    assert lookup.reads == []


def _searches_history(bound: Bound, attempt_id: str) -> bool:
    said: list[str] = []
    with viewed(bound.root) as db:
        db.set_trace_callback(said.append)
        read_attempt(db, attempt_id)
    return any("history_attempt" in sql for sql in said)


def test_only_an_attempt_with_a_candidate_searches_history(
    installed_bound: Bound,
) -> None:
    with started(installed_bound) as rental:
        rental.unclear()
        without = _searches_history(installed_bound, rental.attempt.attempt_id)
        rental.unclear("77")
        with_one = _searches_history(installed_bound, rental.attempt.attempt_id)
    assert (without, with_one) == (False, True)


def test_the_retry_choice_ignores_a_claimed_candidate(installed_site: Site) -> None:
    owner_of_77(installed_site)
    bound = installed_site.bound
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    seen = Lookup([NONE], held=[ExactMatch("other")])
    with failed(bound) as rental:
        rental.unclear("77")
        result, _ = drive(rental, bound, seen, port, original(rental))
    assert result.ticket is not None
    lookup = FakeLookup([NONE], held=[ExactMatch("other")])
    Scene(bound, result.ticket, lookup, Operator("quit")).decide()
    assert released(bound, result.ticket) is not None
    assert seen.reads == lookup.reads == []


def test_the_create_wait_leaves_a_claimed_candidate_unread(
    installed_site: Site,
) -> None:
    owner_of_77(installed_site)
    facts = ProviderFailure(FailureCause.UNREADABLE_RESPONSE, candidate_id="77")
    damaged = ProviderCallError(facts, "scripted damaged reply")
    lookup = Lookup([NONE], held=[ExactMatch("other")])
    with started(installed_site.bound) as rental:
        outcome = create_attempt(rental, Sender([damaged]), lookup, waiting()[0])
    assert isinstance(outcome, Unresolved)
    assert (outcome.observation, lookup.reads) == (NONE, [])
