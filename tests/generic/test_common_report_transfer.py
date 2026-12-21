#!/usr/bin/env python3
# Check transfer estimates per direction from accepted rates and usage.
"""Transfer is estimated per direction from accepted rates and matching usage."""

from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from common_cost_rows import metered, with_bandwidth
from common_cost_support import rate, transfer_quote, usage
from common_render_facts import NOW, volume_quote
from common_render_rows import instance_row

from compute_ops.core.reports.report_cost_types import Basis, Category
from compute_ops.core.reports.report_estimates import transfer_estimate
from compute_ops.providers.base.provider_rates import BandwidthRates

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.providers.base.provider_usage import Usage


def metered_row(
    inbound: str | None = "0.1",
    outbound: str | None = "0.5",
    *,
    seen_in: Usage | None = None,
    seen_out: Usage | None = None,
    unit: str = "GB",
) -> ReportRow:
    """Build a recorded instance with accepted transfer terms and measured usage."""
    base = instance_row(quote=transfer_quote(inbound, outbound, unit))
    return metered(base, inbound=seen_in, outbound=seen_out)


def test_each_direction_uses_its_own_rate_usage_and_period() -> None:
    found = metered_row(seen_in=usage("20"), seen_out=usage("3", hours=5))
    inbound = transfer_estimate(found, Category.INBOUND)
    outbound = transfer_estimate(found, Category.OUTBOUND)
    assert inbound is not None
    assert outbound is not None
    assert (inbound.amount, outbound.amount) == (Decimal("2.0"), Decimal("1.5"))
    assert (inbound.basis, inbound.rate_unit) == (Basis.ACCEPTED_TRANSFER, "GB")
    assert inbound.usage == usage("20")
    assert (outbound.start, outbound.end) == (NOW - timedelta(hours=5), NOW)
    assert (outbound.currency, outbound.rate) == ("USD", Decimal("0.5"))


def test_a_current_rate_never_prices_historical_usage() -> None:
    found = metered_row(seen_in=usage("10"))
    current = BandwidthRates(inbound=rate("99", "GB"))
    estimate = transfer_estimate(with_bandwidth(found, current), Category.INBOUND)
    assert estimate is not None
    assert estimate.amount == 1


def test_a_zero_rate_or_zero_usage_is_a_genuine_zero_amount() -> None:
    found = metered_row("0", "0.5", seen_in=usage("7"), seen_out=usage("0"))
    for direction in (Category.INBOUND, Category.OUTBOUND):
        estimate = transfer_estimate(found, direction)
        assert estimate is not None
        assert estimate.amount == 0


CASES = {
    "absent usage": metered_row(),
    "other direction only": metered_row(seen_out=usage("1")),
    "unit mismatch": metered_row(seen_in=usage("1", "TB")),
    "unsupported unit": metered_row(seen_in=usage("1", "TB"), unit="TB"),
    "not applicable": metered_row(None, seen_in=usage("1")),
    "no terms": metered(instance_row(), inbound=usage("1")),
    "volume terms": metered(instance_row(quote=volume_quote()), inbound=usage("1")),
}


@pytest.mark.parametrize("found", CASES.values(), ids=CASES.keys())
def test_without_exact_matching_inputs_there_is_no_estimate(
    found: ReportRow,
) -> None:
    assert transfer_estimate(found, Category.INBOUND) is None
