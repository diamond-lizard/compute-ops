#!/usr/bin/env python3
# Check the gaps at which the listing is read after an acknowledged delete.
"""Scripted reads and a recorded sleep; nothing else is involved."""

import io

import pytest
from acknowledged_support import ABSENT, LIVE, UNKNOWN
from port_support import at

from compute_ops.core.listed_wait import _reads, listed_until_gone, read_gaps
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.state.deletion_types import DeleteBudget, Presence

DEFAULT = [2, 3, 5, 10, 20, 20, 30]


@pytest.mark.parametrize(
    ("budget", "unseen", "waits"),
    [
        (DeleteBudget(3, 30), False, DEFAULT),
        (DeleteBudget(2, 5), False, [2, 3, 5]),
        (DeleteBudget(1, 7), False, [2, 3, 2]),
        (DeleteBudget(2, 10), False, [2, 3, 5, 10]),
        (DeleteBudget(1, 1), False, [1]),
        (DeleteBudget(2, 50), False, [*DEFAULT, 10]),
        (DeleteBudget(5, 30), False, [*DEFAULT, 30, 30]),
        (DeleteBudget(3, 0), False, [0]),
        (DeleteBudget(3, 30), True, [30, 30, 30]),
        (DeleteBudget(2, 5), True, [5, 5]),
        (DeleteBudget(1, 7), True, [7]),
        (DeleteBudget(3, 0), True, [0, 0, 0]),
    ],
)
def test_a_listed_instance_is_read_until_the_total_is_waited(
    budget: DeleteBudget, waits: list[int], *, unseen: bool
) -> None:
    naps: list[float] = []
    seen: list[int] = []

    def read() -> Presence:
        seen.append(len(naps))
        return LIVE

    preference = ProgressPreference(stream=io.StringIO())
    found = listed_until_gone(
        at(), read, budget, naps.append, preference, unseen_at_start=unseen
    )
    assert (found.seen, found.latest, naps) == (LIVE, True, waits)
    assert seen == list(range(1, len(waits) + 1))
    assert sum(naps) == budget.max_tries * budget.wait_s


@pytest.mark.parametrize(
    ("script", "unseen", "waits"),
    [
        ([ABSENT], False, [2]),
        ([LIVE, LIVE, ABSENT], False, [2, 3, 5]),
        ([UNKNOWN, ABSENT], False, [2, 3]),
        ([LIVE, ABSENT], True, [30, 30]),
    ],
    ids=["at once", "later", "after an unreadable one", "unseen"],
)
def test_the_first_absence_ends_the_wait(
    script: list[Presence], waits: list[int], *, unseen: bool
) -> None:
    reads = iter(script)
    naps: list[float] = []
    preference = ProgressPreference(stream=io.StringIO())
    budget = DeleteBudget(3, 30)
    found = listed_until_gone(
        at(),
        lambda: next(reads),
        budget,
        naps.append,
        preference,
        unseen_at_start=unseen,
    )
    assert (found.seen, found.latest, naps) == (ABSENT, True, waits)


def test_the_progress_advances_by_each_wait() -> None:
    naps: list[float] = []
    advances: list[float] = []
    _reads(lambda: LIVE, read_gaps(150), naps.append, advances.append)
    assert advances == naps
    assert sum(advances) == 150
