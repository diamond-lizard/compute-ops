#!/usr/bin/env python3
# Check measured usage values keep zero, absence and time ordering distinct.
"""Usage must be an exact finite amount over a real, timezone-aware interval."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from repeated_hour import RepeatedHour

from compute_ops.providers.base.provider_usage import TransferUsage, Usage

START = datetime(2026, 1, 1, tzinfo=UTC)
END = START + timedelta(hours=1)


def test_zero_is_measured_usage_and_absence_is_not() -> None:
    zero = Usage(amount=Decimal(0), unit="GB", start=START, end=END)
    assert TransferUsage(inbound=zero).inbound == zero
    assert TransferUsage().inbound is None
    assert TransferUsage(inbound=zero).outbound is None


@pytest.mark.parametrize("amount", [Decimal(-1), Decimal("NaN"), Decimal("Infinity")])
def test_amount_must_be_finite_and_nonnegative(amount: Decimal) -> None:
    with pytest.raises(ValueError, match="amount"):
        Usage(amount=amount, unit="GB", start=START, end=END)


def test_unit_must_be_nonempty() -> None:
    with pytest.raises(ValueError, match="unit"):
        Usage(amount=Decimal(1), unit="", start=START, end=END)


@pytest.mark.parametrize("end", [START, START - timedelta(seconds=1)])
def test_interval_must_have_positive_elapsed_time(end: datetime) -> None:
    with pytest.raises(ValueError, match="interval"):
        Usage(amount=Decimal(1), unit="GB", start=START, end=end)


@pytest.mark.parametrize("field", ["start", "end"])
def test_naive_instants_are_refused(field: str) -> None:
    times = {"start": START, "end": END, field: END.replace(tzinfo=None)}
    with pytest.raises(ValueError, match="timezone-aware"):
        Usage(amount=Decimal(1), unit="GB", **times)


def test_repeated_local_hour_is_ordered_by_utc_instant() -> None:
    zone = RepeatedHour()
    first = datetime(2026, 11, 1, 1, 30, tzinfo=zone)
    second = first.replace(fold=1)
    assert first.replace(tzinfo=None) == second.replace(tzinfo=None)
    usage = Usage(amount=Decimal(1), unit="GB", start=first, end=second)
    assert usage.end.fold == 1
    with pytest.raises(ValueError, match="interval"):
        Usage(amount=Decimal(1), unit="GB", start=second, end=first)
