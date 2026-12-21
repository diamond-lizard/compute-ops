"""Tests for estimates from an accepted price and provider timing evidence."""

from dataclasses import replace
from decimal import Decimal

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.cost_report import cost_fields
from compute_ops.providers.vast.instance_start import started_at
from compute_ops.providers.vast.report_instance_source import ReportInstance

PRICE = Decimal("0.3")
NOW = 1_787_007_200.0
TWO_HOURS_AGO = 1_787_000_000.0
BASE = ReportInstance(
    ref=ResourceId("vast", "9"),
    started_at=TWO_HOURS_AGO,
    inbound_cost=None,
    outbound_cost=None,
    endpoint=None,
)


def test_a_start_time_must_be_a_real_number_to_count() -> None:
    assert started_at({"start_date": TWO_HOURS_AGO}) == TWO_HOURS_AGO
    assert started_at({"start_date": True}) is None
    assert started_at({"start_date": "recently"}) is None
    assert started_at({}) is None


def test_the_estimate_pairs_price_with_the_time_vast_ai_reported() -> None:
    fields = cost_fields(PRICE, BASE, NOW)
    assert fields["price_per_hour"] == float(PRICE)
    estimate = fields["cost_estimate"]
    assert isinstance(estimate, str)
    assert "2.0h" in estimate
    assert "$0.60 so far" in estimate


def test_the_exact_decimal_is_converted_only_to_be_shown() -> None:
    exact = Decimal("0.012345678901234567890123456789")
    fields = cost_fields(exact, BASE, NOW)
    assert fields["price_per_hour"] == 0.012345678901234568
    assert "$0.012/hour" in str(fields["cost_estimate"])


def test_published_rates_reach_the_estimate_from_the_record() -> None:
    published = replace(BASE, inbound_cost=0.0025, outbound_cost=0.0015625)
    fields = cost_fields(PRICE, published, NOW)
    estimate = fields["cost_estimate"]
    assert isinstance(estimate, str)
    assert "bandwidth at $2.56/TB down and $1.60/TB up" in estimate


def test_a_record_without_rates_keeps_the_estimate_original() -> None:
    fields = cost_fields(PRICE, BASE, NOW)
    estimate = fields["cost_estimate"]
    assert isinstance(estimate, str)
    assert "bandwidth at" not in estimate


def test_no_accepted_price_means_nothing_is_estimated() -> None:
    assert cost_fields(None, BASE, NOW) == {}


def test_a_genuine_zero_price_is_shown_as_zero() -> None:
    fields = cost_fields(Decimal(0), BASE, NOW)
    assert fields["price_per_hour"] == 0.0
    assert "$0.00 so far" in str(fields["cost_estimate"])


def test_no_reported_start_time_leaves_the_price_alone() -> None:
    unstarted = replace(BASE, started_at=None)
    assert cost_fields(PRICE, unstarted, NOW) == {"price_per_hour": float(PRICE)}


def test_a_future_start_time_has_cost_nothing_yet() -> None:
    fields = cost_fields(PRICE, replace(BASE, started_at=NOW + 3600.0), NOW)
    estimate = fields["cost_estimate"]
    assert isinstance(estimate, str)
    assert "$0.00 so far" in estimate


def test_a_published_zero_rate_is_shown_and_a_missing_one_is_not() -> None:
    free = replace(BASE, inbound_cost=0.0, outbound_cost=0.0)
    estimate = str(cost_fields(PRICE, free, NOW)["cost_estimate"])
    assert "bandwidth at $0.00/TB down and $0.00/TB up" in estimate
    half = replace(BASE, inbound_cost=0.0, outbound_cost=None)
    assert "bandwidth at" not in str(cost_fields(PRICE, half, NOW)["cost_estimate"])
