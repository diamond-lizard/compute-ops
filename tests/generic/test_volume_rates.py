#!/usr/bin/env python3
# Check the consistency rule between a volume's monthly and hourly rates.
"""The inclusive 0.001% boundary, and zero rates, in exact decimal arithmetic."""

from decimal import Decimal

import pytest

from compute_ops.providers.vast.quote_prices import volume_prices_agree

# 720 x 1000.01 differs from 720 x 1000 by exactly 0.001% of 720000.
MONTHLY = Decimal(720)
SIZE_GB = 1000


@pytest.mark.parametrize(
    ("hourly", "expected"),
    [
        ("1000", True),
        ("1000.01", True),
        ("999.99", True),
        ("1000.0100001", False),
        ("999.9899999", False),
        ("0", False),
    ],
)
def test_the_tolerance_is_inclusive_and_exact(hourly: str, *, expected: bool) -> None:
    assert volume_prices_agree(MONTHLY, Decimal(hourly), SIZE_GB) is expected


def test_two_zero_rates_agree_and_exactly_one_zero_does_not() -> None:
    zero, rate = Decimal(0), Decimal("0.045")
    assert volume_prices_agree(zero, zero, 128)
    assert not volume_prices_agree(zero, rate, 128)
    assert not volume_prices_agree(rate, zero, 128)


@pytest.mark.parametrize("magnitude", ["1", "1e-80"])
def test_large_precision_does_not_round_a_price_back_inside_the_boundary(
    magnitude: str,
) -> None:
    monthly = Decimal(magnitude)
    suffix = "" if magnitude == "1" else "e-80"
    higher = Decimal("1.0000100000000000000000000000000000001" + suffix)
    at_boundary = Decimal("1.00001" + suffix)
    assert volume_prices_agree(monthly, at_boundary, 720)
    assert not volume_prices_agree(monthly, higher, 720)
