#!/usr/bin/env python3
# Check an operator can dismiss a candidate shown without the label, make pytest.
"""Only an interactive yes releases, and only over a complete listing."""

from typing import TYPE_CHECKING

import pytest
from candidate_claim_support import stored
from candidate_dismissal_support import FOREIGN, case

from compute_ops.core.settle_attempt import SettlementDeclinedError
from compute_ops.core.settlement_refusals import CandidateStandsError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.provider_observation import (
    ExactMatch,
    Inconclusive,
    Unlabelled,
)

if TYPE_CHECKING:
    from pathlib import Path

    from candidate_support import Held

    from compute_ops.core.settlement_lookup import Observed

STATES: list[tuple[Held, str]] = [
    (FOREIGN, "is live with a different label"),
    (ExactMatch(None), "is live with no label"),
    (Inconclusive.FAILED_READ, "could not be read"),
]


@pytest.mark.parametrize(("held", "known"), STATES)
def test_an_accepted_dismissal_releases_and_keeps_the_id(
    tmp_path: Path, held: Held, known: str
) -> None:
    at = case(tmp_path)
    at.script([held])
    at.forget()
    shown = at.out.getvalue()
    for words in (
        f"instance vast:77 {known}",
        "does not belong to this rental",
        "not tracked may keep running and billing",
        "Check the Vast console",
    ):
        assert words in shown
    assert "foreign_label" not in shown
    assert at.status() is AttemptStatus.RELEASED
    assert stored(at.bound.root, at.attempt.attempt_id).candidate_id == "77"


def test_a_listing_with_only_the_candidate_unlabelled_is_complete(
    tmp_path: Path,
) -> None:
    at = case(tmp_path)
    at.script([ExactMatch(None)], [Unlabelled(("77",))])
    at.forget()
    assert at.status() is AttemptStatus.RELEASED


@pytest.mark.parametrize(
    "listing",
    [Unlabelled(("77", "8")), Unlabelled(("8",)), Inconclusive.INCOMPLETE_INVENTORY],
)
def test_another_unsettled_listing_refuses_before_asking(
    tmp_path: Path, listing: Observed
) -> None:
    at = case(tmp_path)
    at.script([ExactMatch(None)], [listing])
    with pytest.raises(CandidateStandsError):
        at.forget()
    assert (at.operator.asked, at.status()) == (0, AttemptStatus.UNCLEAR)


def test_a_declined_dismissal_changes_nothing(tmp_path: Path) -> None:
    at = case(tmp_path)
    at.script([FOREIGN])
    at.operator.reply = "no"
    with pytest.raises(SettlementDeclinedError):
        at.forget()
    assert at.status() is AttemptStatus.UNCLEAR
