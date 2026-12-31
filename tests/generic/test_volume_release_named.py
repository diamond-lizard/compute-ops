#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_volume_release_named.py
"""The ID a volume create reply named counts as the saved unproven ID."""

from typing import TYPE_CHECKING

import pytest
from volume_release_support import listing, row, trial

from compute_ops.core.settlement_refusals import CandidateStandsError
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("asked", [0, 1], ids=["before", "after"])
@pytest.mark.parametrize("names", [{}, {"name": "someone else"}], ids=["bare", "named"])
def test_a_listed_named_id_cannot_be_released_or_dismissed(
    tmp_path: Path, asked: int, names: dict[str, str]
) -> None:
    found = trial(tmp_path, named="77")
    message = "volume vast:77 is listed, and a listed volume cannot be dismissed"
    answers = [listing()] * asked + [listing(row(77, **names))]
    with pytest.raises(CandidateStandsError, match=message) as caught:
        found.release(*answers)
    assert "forget --rental-attempt" not in str(caught.value)
    assert found.operator.asked == asked
    assert found.status() is AttemptStatus.UNCLEAR


def test_another_volume_with_the_label_is_refused_naming_both_ids(
    tmp_path: Path,
) -> None:
    found = trial(tmp_path, named="77")
    other = row(5, name=found.attempt.label)
    with pytest.raises(CandidateStandsError, match=r"vast:77.*vast:5"):
        found.release(listing(other))
    assert found.status() is AttemptStatus.UNCLEAR


def test_an_unlisted_named_id_is_shown_and_released_on_the_answer(
    tmp_path: Path,
) -> None:
    found = trial(tmp_path, named="77")
    said = found.release(listing(), listing())
    assert "Its saved unproven ID, volume vast:77, is not listed.\n" in said
    assert found.operator.asked == 1
    assert found.status() is AttemptStatus.RELEASED
