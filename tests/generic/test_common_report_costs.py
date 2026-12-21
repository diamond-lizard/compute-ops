#!/usr/bin/env python3
# Check row costs: ownership gating, zero versus unknown, adoption.
"""Costs exist only for owned, recorded rows and never turn unknown into zero."""

from decimal import Decimal
from typing import TYPE_CHECKING

from common_cost_rows import metered, with_bandwidth, with_compute_rate
from common_cost_support import rate, transfer_quote, usage
from common_render_facts import NOW
from common_render_rows import foreign, instance_row, unrecorded

from compute_ops.core.reports.report_cost_types import Category
from compute_ops.core.reports.report_costs import row_costs
from compute_ops.providers.base.provider_rates import BandwidthRates, RateAvailability

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import ReportRow


def priced_instance() -> ReportRow:
    """Build a rented instance whose current rates differ from accepted terms."""
    base = instance_row(quote=transfer_quote("0.1", "0.5"))
    bandwidth = BandwidthRates(inbound=rate("0", "GB"))
    base = with_bandwidth(with_compute_rate(base, rate("9", "hour")), bandwidth)
    return metered(base, inbound=usage("20"))


def test_foreign_and_unrecorded_rows_have_no_costs_at_all() -> None:
    row = priced_instance()
    assert row_costs(foreign(row), NOW) is None
    assert row_costs(unrecorded(row), NOW) is None
    assert row_costs(row, NOW) is not None


def test_current_rates_stay_apart_from_the_accepted_estimate() -> None:
    costs = row_costs(priced_instance(), NOW)
    assert costs is not None
    assert costs.compute is not None
    assert costs.compute.amount == 1
    assert costs.rates[Category.COMPUTE] == rate("9", "hour")
    assert costs.inbound is not None
    assert costs.inbound.amount == Decimal("2.0")


def test_zero_unknown_and_missing_are_three_different_facts() -> None:
    costs = row_costs(priced_instance(), NOW)
    assert costs is not None
    assert costs.rates[Category.INBOUND] == rate("0", "GB")
    assert costs.rates[Category.OUTBOUND] is RateAvailability.UNKNOWN
    assert costs.outbound is None


def test_a_manual_adoption_shows_current_rates_but_no_accepted_estimates() -> None:
    adopted = with_compute_rate(instance_row(quote=None), rate("9", "hour"))
    costs = row_costs(metered(adopted, inbound=usage("20")), NOW)
    assert costs is not None
    assert costs.rates[Category.COMPUTE] == rate("9", "hour")
    assert (costs.compute, costs.inbound, costs.outbound) == (None, None, None)
