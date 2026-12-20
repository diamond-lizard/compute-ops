#!/usr/bin/env python3
# Assert allocation, exact rates and eligibility through Vast quote searches.
"""Missing and contradictory capacity terms are not interchangeable with zero."""

import json
from decimal import Decimal

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.base.provider_rates import PublishedRate, RateAvailability
from compute_ops.providers.vast.capacity_quotes import (
    capacity_quotes,
    named_capacity_quote,
)
from compute_ops.providers.vast.offer_validation import OfferUnsuitableError

CAPACITY: dict[str, object] = {
    "id": 51,
    "machine_id": 90,
    "disk_space": 955,
    "storage_cost": 90,
    "storage_total_cost": 1,
}


def search(*rows: dict[str, object]) -> ScriptedTransport:
    """Encode exchange data without normalizing its raw quote numbers first."""
    return ScriptedTransport([ok(json.dumps({"offers": rows}))])


def test_both_search_modes_bind_request_without_an_allocation_echo() -> None:
    for machine in (None, 90):
        transport = search(CAPACITY)
        (quote,) = capacity_quotes(scripted_client(transport), 8, machine=machine)
        assert quote.capacity_gb == 955
        assert quote.requested_gb == 8
        assert quote.ineligible_reason is None
        assert quote.storage_rate == PublishedRate(
            amount=Decimal(90), currency="USD", unit="GB/month"
        )
        assert quote.quoted_hourly == PublishedRate(
            amount=Decimal(1), currency="USD", unit="hour"
        )
        expected: dict[str, object] = {"allocated_storage": 8}
        if machine is not None:
            expected["machine_id"] = {"eq": machine}
        assert json.loads(transport.requests[0].body or b"{}") == expected


@pytest.mark.parametrize(
    ("monthly", "hourly", "eligible"),
    [
        (90, 1.00001, True),
        (90, 1.000011, False),
        (0, 0, True),
        (0, 1, False),
        (90, 0, False),
        (None, 1, False),
        (90, None, False),
        (True, 1, False),
        (90, "1", False),
    ],
)
def test_capacity_price_eligibility(
    monthly: object, hourly: object, *, eligible: bool
) -> None:
    transport = search(
        {**CAPACITY, "storage_cost": monthly, "storage_total_cost": hourly}
    )
    (quote,) = capacity_quotes(scripted_client(transport), 8)
    assert (quote.ineligible_reason is None) is eligible
    if monthly is None:
        assert quote.storage_rate is RateAvailability.UNKNOWN
    if hourly is None:
        assert quote.quoted_hourly is None


def test_only_requested_machine_survives_and_default_sized_total_does_not() -> None:
    transport = search({**CAPACITY, "machine_id": 91}, CAPACITY)
    (quote,) = capacity_quotes(scripted_client(transport), 16, machine=90)
    assert quote.extras["vast"]["machine_id"] == 90
    assert (
        quote.ineligible_reason
        == "monthly and hourly prices disagree for the requested allocation"
    )


def test_named_recheck_does_not_substitute_valid_capacity_for_invalid_price() -> None:
    transport = search({**CAPACITY, "id": 52}, {**CAPACITY, "storage_total_cost": 2})
    with pytest.raises(OfferUnsuitableError, match="disagree"):
        named_capacity_quote(scripted_client(transport), 8, machine=90, offer=51)
    assert json.loads(transport.requests[0].body or b"{}") == {
        "allocated_storage": 8,
        "machine_id": {"eq": 90},
    }
