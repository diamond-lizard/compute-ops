#!/usr/bin/env python3
# Check how a listed Vast instance's hourly price is decoded, with make pytest.
"""A missing or unreadable price is unknown and never zero; a zero stays zero."""

from decimal import Decimal

import pytest

from compute_ops.providers.base.provider_rates import PublishedRate, RateAvailability
from compute_ops.providers.vast.instance_observation import instance_info


def hourly(amount: str) -> PublishedRate:
    """Return this many USD per hour."""
    return PublishedRate(amount=Decimal(amount), currency="USD", unit="hour")


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"dph_total": 0.42}, hourly("0.42")),
        ({"dph_total": 0}, hourly("0")),
        ({}, RateAvailability.UNKNOWN),
        ({"dph_total": None}, RateAvailability.UNKNOWN),
        ({"dph_total": "0.42"}, RateAvailability.UNKNOWN),
        ({"dph_total": -0.42}, RateAvailability.UNKNOWN),
    ],
    ids=["number", "zero", "missing", "null", "string", "negative"],
)
def test_only_a_nonnegative_number_is_a_listed_price(
    fields: dict[str, object], expected: PublishedRate | RateAvailability
) -> None:
    found = instance_info({"id": 19, "actual_status": "running", **fields})
    assert found.compute_rate == expected
