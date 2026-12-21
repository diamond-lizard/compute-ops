"""Compute estimates use the accepted rate and the provider's start, exactly."""

from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from common_render_facts import NOW, instance_quote, volume_quote
from common_render_rows import instance_row
from repeated_hour import RepeatedHour

from compute_ops.core.reports.report_cost_types import Basis, Category
from compute_ops.core.reports.report_estimates import compute_estimate
from compute_ops.providers.base.provider_inventory import InstanceInfo

if TYPE_CHECKING:
    from compute_ops.core.reports.report_cost_types import Estimate
    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.core.state.terms import Quote


def row_at(start: datetime | None, quote: Quote | None) -> ReportRow:
    """Build a recorded instance with the given provider start and accepted terms."""
    base = instance_row(quote=quote)
    info = base.observation
    assert isinstance(info, InstanceInfo)
    return replace(base, observation=replace(info, started_at=start))


def amount_after(ago: timedelta, rate: str) -> Decimal:
    """Return the estimated amount for an instance that began ``ago`` before NOW."""
    found = compute_estimate(row_at(NOW - ago, instance_quote(rate)), NOW)
    assert found is not None
    return found.amount


def test_the_estimate_names_its_basis_and_the_exact_span() -> None:
    start = NOW - timedelta(hours=2)
    found = compute_estimate(row_at(start, instance_quote("0.3")), NOW)
    assert found is not None
    assert found.amount == Decimal("0.6")
    assert (found.category, found.basis) == (Category.COMPUTE, Basis.ACCEPTED_HOURLY)
    assert (found.currency, found.rate, found.rate_unit) == (
        "USD",
        Decimal("0.3"),
        "hour",
    )
    assert (found.start, found.end, found.usage) == (start, NOW, None)


def test_a_decimal_rate_is_never_rounded_through_a_float() -> None:
    assert amount_after(timedelta(hours=3), "0.1") == Decimal("0.3")


def test_every_elapsed_microsecond_counts() -> None:
    assert amount_after(timedelta(microseconds=1), "3600000000") == 1
    assert amount_after(timedelta(hours=1, microseconds=1), "3600000000") == (
        3_600_000_001
    )


def test_a_start_in_the_future_has_cost_nothing_yet() -> None:
    assert amount_after(timedelta(hours=-1), "0.5") == 0


@pytest.mark.parametrize(
    "found",
    [
        compute_estimate(row_at(None, instance_quote()), NOW),
        compute_estimate(row_at(NOW, None), NOW),
        compute_estimate(row_at(NOW, volume_quote()), NOW),
    ],
    ids=["no start", "no terms", "volume terms"],
)
def test_an_unknown_input_gives_no_estimate_rather_than_zero(
    found: Estimate | None,
) -> None:
    assert found is None


def test_a_future_start_is_shown_as_now_not_as_a_reversed_interval() -> None:
    found = compute_estimate(row_at(NOW + timedelta(hours=1), instance_quote()), NOW)
    assert found is not None
    assert (found.amount, found.start, found.end) == (Decimal(0), NOW, NOW)


def test_a_repeated_local_hour_counts_the_real_elapsed_time() -> None:
    first = datetime(2026, 11, 1, 1, 30, tzinfo=RepeatedHour())
    second = first.replace(fold=1)
    found = compute_estimate(row_at(first, instance_quote("2")), second)
    assert found is not None
    assert found.amount == 2
    assert (found.start, found.end) == (first, second)
