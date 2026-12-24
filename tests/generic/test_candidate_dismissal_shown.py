#!/usr/bin/env python3
# Check what each release question says is known and at stake, with make pytest.
"""A listed but unreadable candidate, a freed volume and a volume candidate."""

from typing import TYPE_CHECKING

import pytest
from candidate_dismissal_support import Case, case
from candidate_release_support import NONE
from operation_support import update
from rental_recovery_support import failed
from settle_attempt_support import pending
from state_support import ACCOUNT

from compute_ops.core.settlement_refusals import CandidateStandsError
from compute_ops.core.state.attempts import AttemptStatus, mark_unclear
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.provider_observation import Inconclusive, Unlabelled

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

LISTED = "vast:77 is listed with no label, but could not be read"
ALONE = Unlabelled(("77",))


def test_the_question_says_an_unreadable_candidate_is_listed(tmp_path: Path) -> None:
    at = case(tmp_path)
    at.script([Inconclusive.FAILED_READ], [ALONE])
    at.forget()
    assert LISTED in at.out.getvalue()
    assert at.status() is AttemptStatus.RELEASED


def test_a_listing_that_starts_showing_it_voids_the_answer(tmp_path: Path) -> None:
    at = case(tmp_path)
    at.script([Inconclusive.FAILED_READ], [NONE, ALONE])
    with pytest.raises(CandidateStandsError, match=LISTED):
        at.forget()
    assert (at.operator.asked, at.status()) == (1, AttemptStatus.UNCLEAR)


def test_an_ordinary_release_says_the_new_volume_may_be_deleted(
    installed_bound: Bound,
) -> None:
    with failed(installed_bound) as rental:
        rental.unclear("77")
    at = Case(installed_bound, rental.attempt)
    at.forget()
    said = at.out.getvalue()
    assert "Nothing is destroyed now, but a later rental may automatically" in said
    assert "delete this rental's new volume vast:11." in said
    assert at.status() is AttemptStatus.RELEASED


def test_a_volume_candidate_is_never_offered_for_dismissal(tmp_path: Path) -> None:
    bound, attempt = pending(tmp_path, volume=True)
    with writer(bound.root) as owner, update(owner) as db:
        mark_unclear(db, ACCOUNT, attempt.attempt_id, 3, "77")
    at = Case(bound, attempt)
    at.script([Inconclusive.FAILED_READ])
    with pytest.raises(CandidateStandsError) as caught:
        at.forget()
    assert "forget --rental-attempt" not in str(caught.value)
    assert (at.operator.asked, at.status()) == (0, AttemptStatus.UNCLEAR)
