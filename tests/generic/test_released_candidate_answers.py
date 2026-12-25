#!/usr/bin/env python3
# Check which releases keep a candidate: retry, quit, dismissal and ownership.
"""Releases come from the production paths; only provider answers are scripted."""

from typing import TYPE_CHECKING

import pytest
from candidate_claim_support import owner_of_77, pending_with_77
from candidate_dismissal_support import FOREIGN, case
from candidate_release_support import NONE
from destroy_support import site, site_from_bound
from released_candidate_support import release_rows, released_with
from retry_quit_support import Scene
from returned_scene_support import found
from settle_attempt_support import FakeLookup, Operator, access_to
from settle_run_support import run
from test_candidate_retry_quit import cleaned

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


@pytest.mark.parametrize("reply", ["retry", "quit"])
def test_retry_and_quit_keep_the_candidate(installed_bound: Bound, reply: str) -> None:
    ticket = cleaned(installed_bound, NONE)
    assert ticket is not None
    Scene(installed_bound, ticket, FakeLookup([NONE]), Operator(reply)).decide()
    assert release_rows(installed_bound.root) == [(ticket.label, "77")]
    (item,) = found(site_from_bound(installed_bound), ("77", None))
    assert (item.candidate, item.attempt_id) == (True, ticket.attempt_id)


def test_a_dismissed_candidate_does_not_stop(tmp_path: Path) -> None:
    at = case(tmp_path)
    at.script([FOREIGN])
    at.forget()
    assert release_rows(at.bound.root) == [(at.attempt.label, None)]
    place = site_from_bound(at.bound)
    assert found(place, ("77", None)) == ()
    assert found(place, ("77", "renamed")) == ()


def test_a_candidate_owned_at_release_is_not_kept(tmp_path: Path) -> None:
    place = site(tmp_path)
    owner = owner_of_77(place)
    attempt = pending_with_77(place.bound.root)
    access, _ = access_to(place.bound)
    lookup = FakeLookup([NONE])
    run(access, lookup, attempt.attempt_id, Operator().confirmation())
    assert release_rows(place.bound.root) == [(attempt.label, None)]
    assert owner != attempt.attempt_id
    # The owner's own past still counts: it was forgotten.
    assert [item.candidate for item in found(place, ("77", None))] == [False]


def test_a_candidate_confirmed_elsewhere_later_stops_counting(tmp_path: Path) -> None:
    place = site(tmp_path)
    sent = released_with(place.bound, "77")
    assert [item.candidate for item in found(place, ("77", None))] == [True]
    owner_of_77(place)
    assert release_rows(place.bound.root)[0] == (sent.label, "77")
    assert [item.candidate for item in found(place, ("77", None))] == [False]
