#!/usr/bin/env python3
# Check the consistency rule between a volume's monthly and hourly rates.
"""The inclusive 0.001% boundary, and zero rates, in exact decimal arithmetic."""

from decimal import Decimal

import pytest

from compute_ops.providers.vast.volume_rates import consistent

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
    assert consistent(MONTHLY, Decimal(hourly), SIZE_GB) is expected


def test_two_zero_rates_agree_and_exactly_one_zero_does_not() -> None:
    zero, rate = Decimal(0), Decimal("0.045")
    assert consistent(zero, zero, 128)
    assert not consistent(zero, rate, 128)
    assert not consistent(rate, zero, 128)
