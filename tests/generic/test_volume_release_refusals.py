#!/usr/bin/env python3
# Check which volume listings stop a release before and after its question.
"""Every refusal leaves the attempt unclear and sends nothing but listing reads."""

from typing import TYPE_CHECKING

import pytest
from fake_transport import ok, server_error
from volume_release_support import listing, row, trial

from compute_ops.core.settlement_refusals import (
    CandidateStandsError,
    LiveMatchError,
    UnverifiedAbsenceError,
)
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.volume_names import NAME_FIELDS

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import Answer
    from volume_release_support import Trial

UNREAD = "The volume listing could not be read completely"
# Ways of not reading the whole listing; a failed read is tried three times.
BROKEN: dict[str, list[Answer]] = {
    "failed": [server_error(), server_error(), server_error()],
    "cursor": [listing(next_token="more")],
    "malformed": [listing({"id": "x"})],
    "no-rows": [ok("{}")],
    "duplicate": [listing(row(5), row(5))],
}
WHEN = pytest.mark.parametrize("asked", [0, 1], ids=["before", "after"])


def refused(
    found: Trial, asked: int, refusal: type[Exception], message: str, *bad: Answer
) -> str:
    """Give a good listing first when ``asked``; require and return this refusal."""
    answers = [listing()] * asked + list(bad)
    with pytest.raises(refusal, match=message) as caught:
        found.release(*answers)
    assert found.operator.asked == asked
    assert found.sent() == [("GET", "volumes")] * len(answers)
    assert found.status() is AttemptStatus.UNCLEAR
    return str(caught.value)


@WHEN
@pytest.mark.parametrize("case", BROKEN)
def test_a_listing_not_read_in_full_releases_nothing(
    tmp_path: Path, case: str, asked: int
) -> None:
    done = "nothing was released" if asked else "nothing was asked or released"
    message = f"{UNREAD}, so {done}; check your volumes in the Vast console"
    refused(trial(tmp_path), asked, StateError, message, *BROKEN[case])


@WHEN
@pytest.mark.parametrize("field", NAME_FIELDS)
def test_the_exact_label_in_any_name_field_is_a_live_match(
    tmp_path: Path, field: str, asked: int
) -> None:
    found = trial(tmp_path)
    other = next(name for name in NAME_FIELDS if name != field)
    names = {other: "different", field: found.attempt.label}
    message = "destroy-volume vast:5"
    refused(found, asked, LiveMatchError, message, listing(row(5, **names)))


def test_a_shown_volume_renamed_to_the_label_is_a_live_match(tmp_path: Path) -> None:
    found = trial(tmp_path)
    after = listing(row(5, name=found.attempt.label))
    with pytest.raises(LiveMatchError, match="destroy-volume vast:5"):
        found.release(listing(row(5, name="mine")), after)
    assert "vast:5 (name mine)" in found.said
    assert (found.operator.asked, found.status()) == (1, AttemptStatus.UNCLEAR)


@WHEN
def test_two_volumes_with_the_label_are_ambiguous(tmp_path: Path, asked: int) -> None:
    found = trial(tmp_path)
    label = found.attempt.label
    both = listing(row(5, name=label), row(6, label=label))
    refused(found, asked, UnverifiedAbsenceError, "several resources", both)


@WHEN
def test_a_listed_candidate_cannot_be_dismissed(tmp_path: Path, asked: int) -> None:
    message = "volume vast:77 is listed, and a listed volume cannot be dismissed"
    found = trial(tmp_path, candidate="77")
    said = refused(found, asked, CandidateStandsError, message, listing(row(77)))
    assert "forget --rental-attempt" not in said


def test_a_volume_which_the_question_did_not_show_refuses(tmp_path: Path) -> None:
    refused(trial(tmp_path), 1, StateError, "now shows vast:8 ", listing(row(8)))
