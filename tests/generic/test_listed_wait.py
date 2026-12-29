#!/usr/bin/env python3
# Check the notice, the progress and the verdict of the wait for a listing.
"""Scripted reads and a recorded sleep; nothing else is involved."""

import io

import pytest
from acknowledged_support import ABSENT, LIVE, UNKNOWN
from fake_terminal import FakeTerminal
from port_support import at

from compute_ops.core.listed_wait import listed_until_gone
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.state.deletion_types import DeleteBudget, Presence


@pytest.mark.parametrize("watched", [False, True], ids=["captured", "terminal"])
def test_the_notice_always_appears_and_progress_only_where_watched(
    *, watched: bool
) -> None:
    out = FakeTerminal() if watched else io.StringIO()
    naps: list[float] = []
    preference = ProgressPreference(stream=out)
    budget = DeleteBudget(3, 30)
    reads = iter([LIVE, ABSENT])
    found = listed_until_gone(
        at(),
        lambda: next(reads),
        budget,
        naps.append,
        preference,
        unseen_at_start=False,
    )
    assert (found.seen, naps) == (ABSENT, [2, 3])
    said = out.getvalue()
    assert said.count("acknowledged and saved") == 1
    assert "waiting at most 90 seconds" in said
    assert ("Waiting for instance vast:9" in said) is watched


@pytest.mark.parametrize(
    ("script", "seen", "latest"),
    [
        ([LIVE, LIVE], LIVE, True),
        ([LIVE, UNKNOWN], LIVE, False),
        ([UNKNOWN, UNKNOWN], UNKNOWN, False),
    ],
)
def test_the_verdict_says_whether_the_last_read_completed(
    script: list[Presence], seen: Presence, *, latest: bool
) -> None:
    reads = iter(script)
    preference = ProgressPreference(stream=io.StringIO())
    found = listed_until_gone(
        at(),
        lambda: next(reads),
        DeleteBudget(1, 5),
        lambda _: None,
        preference,
        unseen_at_start=False,
    )
    assert (found.seen, found.latest) == (seen, latest)
