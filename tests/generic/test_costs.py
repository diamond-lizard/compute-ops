"""Tests for what an instance has cost so far."""

from decimal import Decimal

from compute_ops.core.costs import (
    accrued_cost,
    bandwidth_rate,
    describe_cost,
    elapsed_hours,
)

HOUR = 3600.0
RATE = Decimal("0.4")


def test_elapsed_time_is_measured_in_hours() -> None:
    assert elapsed_hours(1000.0, 1000.0 + 2 * HOUR) == 2.0


def test_a_start_time_in_the_future_counts_as_no_time_at_all() -> None:
    assert elapsed_hours(2000.0, 1000.0) == 0.0


def test_cost_is_the_price_for_as_long_as_it_has_run() -> None:
    assert accrued_cost(RATE, 2.5) == Decimal("1.0")
    assert accrued_cost(Decimal(0), 100.0) == Decimal(0)
    assert accrued_cost(Decimal("1.5"), 0.0) == Decimal(0)


def test_the_description_says_the_estimate_covers_the_instance_alone() -> None:
    described = describe_cost(RATE, 3.0)
    assert "3.0h" in described
    assert "$0.400/hour" in described
    assert "$1.20 so far" in described
    assert "volume storage is charged separately" in described


def test_the_plain_description_is_character_exact() -> None:
    assert describe_cost(RATE, 3.0) == (
        "running for 3.0h at $0.400/hour, about $1.20 so far "
        "(instance only; volume storage is charged separately)"
    )


def test_both_known_rates_switch_to_the_bandwidth_parenthetical() -> None:
    described = describe_cost(RATE, 3.0, inet_down_cost=0.0025, inet_up_cost=0.0015625)
    assert described == (
        "running for 3.0h at $0.400/hour, about $1.20 so far "
        "(instance only; volume storage and bandwidth charged separately "
        "--- bandwidth at $2.56/TB down and $1.60/TB up)"
    )


def test_one_rate_without_the_other_keeps_the_plain_sentence() -> None:
    half = describe_cost(RATE, 3.0, inet_down_cost=0.0025)
    assert "bandwidth" not in half
    assert half.endswith("(instance only; volume storage is charged separately)")


def test_a_published_rate_reads_per_terabyte() -> None:
    assert bandwidth_rate(0.0025) == "$2.56/TB"


def test_an_unpublished_rate_says_so() -> None:
    assert bandwidth_rate(None) == "n/p"


def test_a_free_tier_stays_a_plain_zero() -> None:
    assert bandwidth_rate(0.0) == "$0.00/TB"
