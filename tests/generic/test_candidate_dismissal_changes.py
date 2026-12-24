#!/usr/bin/env python3
# Check a dismissal answer is void once what was shown no longer holds, make pytest.
"""The candidate, the listing and the installation are read again under the lock."""

from typing import TYPE_CHECKING

import pytest
from candidate_dismissal_support import FOREIGN, case
from candidate_release_support import NONE
from installation_support import restore_copy

from compute_ops.core.settlement_refusals import CandidateStandsError, LiveMatchError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import (
    ExactMatch,
    Inconclusive,
    Unlabelled,
)

if TYPE_CHECKING:
    from pathlib import Path

    from candidate_support import Held

    from compute_ops.core.settlement_lookup import Observed

BLANK = ExactMatch(None)


@pytest.mark.parametrize(
    ("held", "answers", "refusal", "said"),
    [
        ([FOREIGN, None], [NONE], CandidateStandsError, "with this attempt's label"),
        ([FOREIGN, BLANK], [NONE], CandidateStandsError, "with no label"),
        (
            [FOREIGN, Inconclusive.FAILED_READ],
            [NONE],
            CandidateStandsError,
            "could not be read",
        ),
        ([BLANK], [NONE, Unlabelled(("77", "8"))], CandidateStandsError, "vast:8"),
        ([FOREIGN], [NONE, Inconclusive.FAILED_READ], CandidateStandsError, "vast:77"),
        ([FOREIGN], [NONE, ExactMatch(ResourceId("vast", "77"))], LiveMatchError, "77"),
    ],
)
def test_a_change_during_the_question_voids_the_answer(
    tmp_path: Path,
    held: list[Held | None],
    answers: list[Observed],
    refusal: type[Exception],
    said: str,
) -> None:
    at = case(tmp_path)
    label = ExactMatch(at.attempt.label)
    at.script([label if item is None else item for item in held], answers)
    with pytest.raises(refusal, match=said):
        at.forget()
    assert (at.operator.asked, at.status()) == (1, AttemptStatus.UNCLEAR)


def test_a_candidate_gone_under_the_lock_is_an_ordinary_release(
    tmp_path: Path,
) -> None:
    at = case(tmp_path)
    at.script([FOREIGN, NONE])
    at.forget()
    assert at.status() is AttemptStatus.RELEASED


def test_an_installation_change_voids_the_answer(tmp_path: Path) -> None:
    at = case(tmp_path)
    at.script([FOREIGN])
    root = at.bound.root
    at.operator.during = lambda: restore_copy(root, local_evidence(root).observed)
    with pytest.raises(StateError, match="changed"):
        at.forget()
    assert at.status() is AttemptStatus.UNCLEAR
