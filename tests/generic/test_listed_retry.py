#!/usr/bin/env python3
# Check what retry-or-quit lists and what refuses its answer, make pytest.
"""Real failed rentals; the lookup, the listing and the answers are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from candidate_release_support import NONE
from retry_quit_support import Scene, earned, released, untouched
from returned_listing_support import FAILED, PARTIAL, Listing, showing
from settle_attempt_support import FakeLookup, Operator
from state_fixtures import bind

from compute_ops.core.retry_quit_choice import Disposition
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.verified_account import (
    RESTRICTED_KEY_WARNING,
    UNSEEN_INSTANCES_WARNING,
)

if TYPE_CHECKING:
    from pathlib import Path

    from returned_listing_support import Answer

LINE = "vast:88 (label x): current rate unknown"
ONE = showing(("88", "x"))
UNREAD = "could not be read completely"


def choice(folder: Path, *answers: Answer) -> Scene:
    """Offer retry-or-quit over this listing to an operator who answers retry."""
    bound = bind(folder)
    lookup, operator = FakeLookup([NONE]), Operator("retry")
    scene = Scene(bound, earned(bound), lookup, operator)
    scene.listing = Listing(list(answers))
    return scene


@pytest.mark.parametrize("later", [ONE, showing()], ids=["same", "vanished"])
def test_a_retry_over_a_shown_instance_is_released(
    tmp_path: Path, later: Answer
) -> None:
    scene = choice(tmp_path, ONE, later)
    assert scene.decide().disposition is Disposition.RETRY
    assert LINE in scene.out.getvalue()
    assert scene.listing.reads == 2
    assert released(scene.bound, scene.ticket) is not None


@pytest.mark.parametrize(
    ("answers", "refused"),
    [
        ([showing(), ONE], "now shows vast:88 without"),
        ([FAILED, ONE], "now shows vast:88 without"),
        ([FAILED, FAILED], f"{UNREAD}, so nothing was released"),
        ([showing(), PARTIAL], f"{UNREAD}, so nothing was released"),
    ],
    ids=["appeared", "unread-then-listed", "unread-twice", "partial-later"],
)
def test_a_retry_refuses_what_it_did_not_show(
    tmp_path: Path, answers: list[Answer], refused: str
) -> None:
    scene = choice(tmp_path, *answers)
    with pytest.raises(StateError, match=refused):
        scene.decide()
    assert scene.operator.asked == 1
    assert untouched(scene.bound, scene.ticket)


def test_an_unread_first_listing_is_said_and_the_recheck_decides(
    tmp_path: Path,
) -> None:
    scene = choice(tmp_path, PARTIAL, showing())
    assert scene.decide().disposition is Disposition.RETRY
    assert f"{UNREAD}, so instances without a local record" in scene.out.getvalue()
    assert released(scene.bound, scene.ticket) is not None


@pytest.mark.parametrize(
    "first", [showing(), ONE, PARTIAL], ids=["none", "one", "unread"]
)
@pytest.mark.parametrize("sighted", [True, False], ids=["sighted", "unproven"])
def test_the_question_ends_with_a_warning_only_for_an_unproven_key(
    tmp_path: Path, first: Answer, *, sighted: bool
) -> None:
    scene, shown = choice(tmp_path, first), list[str]()
    scene.proofs = (replace(scene.bound.account, sees_every_instance=sighted),)
    scene.operator = Operator("wait", lambda: shown.append(scene.out.getvalue()))
    scene.decide()
    (question,) = shown
    assert (question.splitlines()[-1] == UNSEEN_INSTANCES_WARNING) is not sighted
    assert question.count(UNSEEN_INSTANCES_WARNING) == int(not sighted)
    assert RESTRICTED_KEY_WARNING not in question
