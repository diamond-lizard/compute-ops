#!/usr/bin/env python3
# Pin half-open window attribution and bounds validation.
"""A charge window attributes by half-open bounds and never prorates."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from charge_evidence_fixtures import OPENS, WINDOW, hour
from repeated_hour import RepeatedHour

from compute_ops.providers.base.provider_ledger import ChargeWindow, Placement

I, O, S = Placement.INSIDE, Placement.OUTSIDE, Placement.STRADDLING  # noqa: E741


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (0, 0, I),
        (23, 23, I),
        (24, 24, O),
        (-1, -1, O),
        (0, 24, I),
        (-1, 0, O),
        (24, 25, O),
        (23, 25, S),
        (-1, 1, S),
        (-1, 25, S),
    ],
)
def test_points_and_durations_use_half_open_bounds(
    start: int, end: int, expected: Placement
) -> None:
    assert WINDOW.place(hour(start), hour(end)) is expected


def test_bounds_must_be_aware_and_nonempty_and_are_normalized_to_utc() -> None:
    with pytest.raises(ValueError, match="timezone"):
        ChargeWindow(start=datetime(2026, 1, 2), end=hour(1))  # noqa: DTZ001
    with pytest.raises(ValueError, match="nonempty"):
        ChargeWindow(start=OPENS, end=OPENS)
    local = timezone(timedelta(hours=2))
    window = ChargeWindow(start=OPENS.astimezone(local), end=hour(1).astimezone(local))
    assert window.start.tzinfo is UTC
    assert window == ChargeWindow(start=OPENS, end=hour(1))


def test_intersection_is_empty_for_touching_windows() -> None:
    later = ChargeWindow(start=hour(24), end=hour(48))
    assert WINDOW.intersect(later) is None
    shifted = ChargeWindow(start=hour(12), end=hour(36))
    assert WINDOW.intersect(shifted) == ChargeWindow(start=hour(12), end=hour(24))


FIRST = datetime(2026, 11, 1, 1, 30, tzinfo=RepeatedHour())
SECOND = FIRST.replace(fold=1)
BOUND = datetime(2026, 11, 1, 6, tzinfo=UTC)


def test_repeated_local_hours_are_placed_by_instant_not_wall_time() -> None:
    tail = ChargeWindow(start=BOUND, end=BOUND + timedelta(hours=1))
    assert tail.place(FIRST, FIRST) is Placement.OUTSIDE
    assert tail.place(SECOND, SECOND) is Placement.INSIDE
    assert tail.place(FIRST, SECOND) is Placement.STRADDLING
    with pytest.raises(ValueError, match="reversed"):
        tail.place(SECOND, FIRST)


def test_repeated_hour_bounds_form_a_real_hour_and_reversed_bounds_are_empty() -> None:
    hour_long = ChargeWindow(start=FIRST, end=SECOND)
    assert hour_long.end - hour_long.start == timedelta(hours=1)
    with pytest.raises(ValueError, match="nonempty"):
        ChargeWindow(start=SECOND, end=FIRST)


def test_non_utc_offsets_are_compared_as_instants_and_naive_stamps_refused() -> None:
    local = timezone(timedelta(hours=2))
    assert WINDOW.place(hour(0).astimezone(local), hour(24).astimezone(local)) is I
    with pytest.raises(ValueError, match="timezone"):
        WINDOW.place(datetime(2026, 1, 2), hour(1))  # noqa: DTZ001
