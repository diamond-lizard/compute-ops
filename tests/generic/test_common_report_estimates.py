"""Compute estimates use the accepted rate and the provider's start, exactly."""

from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from common_render_facts import NOW, instance_quote, volume_quote
from common_render_rows import instance_row, volume_row

from compute_ops.core.reports.report_estimates import (
    compute_estimate,
    storage_projection,
)
from compute_ops.providers.base.provider_inventory import InstanceInfo

if TYPE_CHECKING:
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
    return Decimal(str(found["amount"]))


def test_the_estimate_names_its_basis_and_the_exact_span() -> None:
    start = NOW - timedelta(hours=2)
    found = compute_estimate(row_at(start, instance_quote("0.3")), NOW)
    assert found is not None
    assert Decimal(str(found["amount"])) == Decimal("0.6")
    assert found["basis"] == "accepted_hourly_rate"
    assert found["scope"] == "instance compute only"
    assert found["currency"] == "USD"
    assert (found["from"], found["to"]) == (start.isoformat(), NOW.isoformat())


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
    found: dict[str, object] | None,
) -> None:
    assert found is None


def test_storage_is_projected_only_from_volume_terms_and_a_verified_size() -> None:
    found = storage_projection(volume_row(quote=volume_quote(), size=10))
    assert found is not None
    assert Decimal(str(found["amount"])) == Decimal("2.0")
    assert storage_projection(volume_row(quote=volume_quote())) is None
    assert storage_projection(volume_row(quote=instance_quote(), size=10)) is None
    assert storage_projection(instance_row(quote=volume_quote())) is None
