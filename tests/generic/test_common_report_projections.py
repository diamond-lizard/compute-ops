#!/usr/bin/env python3
# Check monthly storage projections at accepted and current rates.
"""Monthly storage is projected from a verified size at each rate separately."""

from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from common_cost_rows import with_storage_rate
from common_cost_support import rate, storage_quote
from common_render_rows import instance_row, volume_row

from compute_ops.core.reports.report_cost_types import Basis
from compute_ops.core.reports.report_projections import (
    accepted_storage,
    current_storage,
)
from compute_ops.providers.base.provider_rates import RateAvailability

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.providers.base.provider_rates import ObservedRate


def stored(
    size: int | None, *, accepted: str | None, current: ObservedRate | None
) -> ReportRow:
    """Build a recorded volume of a verified size with each rate optional."""
    quote = None if accepted is None else storage_quote(accepted)
    row = volume_row(quote=quote, size=size)
    return row if current is None else with_storage_rate(row, current)


def test_accepted_and_current_differ_and_use_the_verified_size() -> None:
    row = stored(4, accepted="0.2", current=rate("0.3", "GB/month", "EUR"))
    accepted, current = accepted_storage(row), current_storage(row)
    assert accepted is not None
    assert current is not None
    assert (accepted.amount, current.amount) == (Decimal("0.8"), Decimal("1.2"))
    assert (accepted.basis, current.basis) == (
        Basis.ACCEPTED_STORAGE,
        Basis.CURRENT_STORAGE,
    )
    assert (accepted.size_gb, current.size_gb) == (4, 4)
    assert (accepted.currency, current.currency) == ("USD", "EUR")
    assert (accepted.rate_unit, current.rate_unit, current.horizon) == (
        "GB/month",
        "GB/month",
        "month",
    )


def test_an_adopted_volume_has_a_current_projection_but_no_accepted_one() -> None:
    row = stored(10, accepted=None, current=rate("0.3", "GB/month"))
    assert accepted_storage(row) is None
    current = current_storage(row)
    assert current is not None
    assert current.amount == Decimal("3.0")


def test_an_unknown_current_rate_does_not_hide_the_accepted_projection() -> None:
    row = stored(10, accepted="0.2", current=RateAvailability.UNKNOWN)
    assert current_storage(row) is None
    accepted = accepted_storage(row)
    assert accepted is not None
    assert accepted.amount == Decimal("2.0")


def test_a_genuine_zero_current_rate_projects_zero() -> None:
    found = current_storage(stored(10, accepted=None, current=rate("0", "GB/month")))
    assert found is not None
    assert found.amount == 0


def test_a_current_rate_without_a_monthly_unit_projects_nothing() -> None:
    for unit_rate in (rate("0.3", "hour"), RateAvailability.NOT_APPLICABLE):
        assert current_storage(stored(10, accepted=None, current=unit_rate)) is None


ROWS = {
    "unknown size": stored(None, accepted="0.2", current=rate("0.3", "GB/month")),
    "instance": instance_row(quote=storage_quote("0.2")),
}


@pytest.mark.parametrize("row", ROWS.values(), ids=ROWS.keys())
def test_without_a_verified_size_there_is_no_projection(row: ReportRow) -> None:
    assert accepted_storage(row) is None
    assert current_storage(row) is None
