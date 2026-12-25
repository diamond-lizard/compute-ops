#!/usr/bin/env python3
# Check what the release question lists and what refuses its answer, make pytest.
"""Real attempts and state; the lookup, the listing and the answers are scripted."""

from typing import TYPE_CHECKING

import pytest
from candidate_dismissal_support import FOREIGN
from candidate_release_support import NONE, with_candidate
from fake_waiting import FakeClock, instant_waiting
from listed_wire_support import answered
from returned_listing_support import FAILED, PARTIAL, Listing, showing
from settle_attempt_support import FakeLookup, Operator, access_to, pending, status

from compute_ops.core.settle_attempt import Request, settle_attempt
from compute_ops.core.settlement_session import Session
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from returned_listing_support import Answer
    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt

ONE, LINE = showing(("88", "x")), "vast:88 (label x): current rate unknown"
UNREAD = "could not be read completely"


def release(
    bound: Bound,
    attempt: Attempt,
    listing: Listing,
    operator: Operator,
    lookup: FakeLookup,
) -> str:
    """Settle the attempt over this listing and return what was shown."""
    access, _ = access_to(bound)
    session = Session(access, lookup, listing)
    ask, out = answered(operator)
    request = Request(attempt.attempt_id, ask, instant_waiting(FakeClock()))
    settle_attempt(access.root, lambda _: session, request)
    return out.getvalue()


@pytest.mark.parametrize("later", [ONE, showing()], ids=["same", "vanished"])
def test_a_shown_instance_does_not_stop_the_release(
    tmp_path: Path, later: Answer
) -> None:
    bound, attempt = pending(tmp_path)
    listing, operator = Listing([ONE, later]), Operator()
    said = release(bound, attempt, listing, operator, FakeLookup([NONE]))
    assert LINE in said
    assert (operator.asked, listing.reads) == (1, 2)
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED


@pytest.mark.parametrize(
    ("answers", "refused", "asked"),
    [
        ([showing(), ONE], "now shows vast:88 without", 1),
        ([FAILED], UNREAD, 0),
        ([PARTIAL], UNREAD, 0),
        ([showing(), FAILED], f"{UNREAD}, so nothing was released", 1),
        ([showing(), PARTIAL], f"{UNREAD}, so nothing was released", 1),
    ],
    ids=["appeared", "failed", "partial", "failed-later", "partial-later"],
)
def test_a_release_refuses_what_it_did_not_show(
    tmp_path: Path, answers: list[Answer], refused: str, asked: int
) -> None:
    bound, attempt = pending(tmp_path)
    operator = Operator()
    with pytest.raises(StateError, match=refused):
        release(bound, attempt, Listing(answers), operator, FakeLookup([NONE]))
    assert operator.asked == asked
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_a_volume_release_lists_no_instance(tmp_path: Path) -> None:
    bound, attempt = pending(tmp_path, volume=True)
    listing = Listing([FAILED])
    release(bound, attempt, listing, Operator(), FakeLookup([NONE]))
    assert listing.reads == 0
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED


def test_a_dismissal_lists_the_candidate_with_the_rest(tmp_path: Path) -> None:
    bound, attempt = with_candidate(tmp_path)
    listing = Listing([showing(("77", "other"), ("88", "x"))])
    lookup = FakeLookup([NONE], held=[FOREIGN])
    said = release(bound, attempt, listing, Operator(), lookup)
    assert "does not belong to this rental" in said
    assert "vast:77 (label other): current rate unknown" in said
    assert LINE in said
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED
