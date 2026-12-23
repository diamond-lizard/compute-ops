#!/usr/bin/env python3
# Check that a standing candidate blocks retry-or-quit, with make pytest.
"""Both the cleanup's final negative and the locked recheck read the candidate."""

from typing import TYPE_CHECKING

import pytest
from candidate_release_support import NONE, STANDING
from create_attempt_support import Lookup
from destroy_resume_support import KindPort
from rental_recovery_support import drive, failed, original, tries
from retry_quit_support import Scene, released, untouched
from settle_attempt_support import FakeLookup, Operator

from compute_ops.core.deletion_port import Sent
from compute_ops.core.settlement_refusals import CandidateStandsError
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.provider_observation import ExactMatch

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from candidate_support import Held
    from state_fixtures import Bound

    from compute_ops.core.retry_quit_state import Ticket


def cleaned(bound: Bound, held: Held) -> Ticket | None:
    """Run the original cleanup of a failed rental whose instance has a candidate."""
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])
    lookup = Lookup([NONE], held=[held])
    with failed(bound) as rental:
        rental.unclear("77")
        result, _ = drive(rental, bound, lookup, port, original(rental))
    return result.ticket


def test_a_standing_candidate_earns_no_retry_or_quit(installed_bound: Bound) -> None:
    assert cleaned(installed_bound, ExactMatch("other")) is None
    assert tries(installed_bound) == []


@pytest.mark.parametrize("held", STANDING)
def test_retry_or_quit_rereads_the_candidate_under_the_lock(
    installed_bound: Bound, held: Held
) -> None:
    ticket = cleaned(installed_bound, NONE)
    assert ticket is not None
    lookup = FakeLookup([NONE], held=[held])
    scene = Scene(installed_bound, ticket, lookup, Operator("quit"))
    with pytest.raises(CandidateStandsError, match="vast:77"):
        scene.decide()
    assert untouched(installed_bound, ticket)


def test_retry_or_quit_releases_past_an_absent_candidate(
    installed_bound: Bound,
) -> None:
    ticket = cleaned(installed_bound, NONE)
    assert ticket is not None
    lookup = FakeLookup([NONE])
    Scene(installed_bound, ticket, lookup, Operator("quit")).decide()
    assert released(installed_bound, ticket) is not None
    assert [read[1] for read in lookup.reads] == ["77"]
