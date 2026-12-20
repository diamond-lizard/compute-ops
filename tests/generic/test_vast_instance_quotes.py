#!/usr/bin/env python3
"""Neutral offers must keep exact identities and complete, comparable terms."""

import json
from decimal import Decimal

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.base.provider_filters import Requirement
from compute_ops.providers.base.provider_rates import PublishedRate, RateAvailability
from compute_ops.providers.vast.instance_quote_search import (
    instance_quotes,
    named_instance_quote,
)
from compute_ops.providers.vast.offer_query import OfferFilters
from compute_ops.providers.vast.vast_errors import MalformedResponseError

NEED = Requirement(gpu_count=1, vram_per_gpu_gb=16, disk_gb=64)
OFFER = {
    "id": 71,
    "ask_contract_id": 71,
    "machine_id": 90,
    "gpu_name": "GPU",
    "num_gpus": 1,
    "gpu_ram": 16384,
    "disk_space": 64,
    "is_bid": False,
    "dph_total": 1,
    "inet_down_cost": 0,
    "inet_up_cost": 2,
}


def wire(*rows: dict[str, object]) -> ScriptedTransport:
    """Return exactly one scripted quote-search response."""
    return ScriptedTransport([ok(json.dumps({"offers": rows}))])


def test_named_recheck_retains_allocation_and_published_zero() -> None:
    transport = wire(OFFER)
    quote = named_instance_quote(scripted_client(transport), 71, NEED)
    assert quote.ineligible_reason is None
    assert quote.bandwidth.inbound == PublishedRate(
        amount=Decimal(0), currency="USD", unit="GB"
    )
    assert quote.bandwidth.outbound == PublishedRate(
        amount=Decimal(2), currency="USD", unit="GB"
    )
    assert json.loads(transport.requests[0].body or b"{}") == {
        "ask_contract_id": {"eq": 71},
        "allocated_storage": 64,
        "limit": 5,
    }


@pytest.mark.parametrize(
    "rows",
    [
        (OFFER, OFFER),
        ({**OFFER, "id": 72},),
        ({**OFFER, "id": 72, "ask_contract_id": 72},),
    ],
)
def test_named_recheck_never_substitutes_a_contradictory_or_duplicate_id(
    rows: tuple[dict[str, object], ...],
) -> None:
    with pytest.raises(MalformedResponseError):
        named_instance_quote(scripted_client(wire(*rows)), 71, NEED)


@pytest.mark.parametrize("field", ["inet_down_cost", "inet_up_cost"])
def test_missing_or_unpublished_bandwidth_is_ineligible(field: str) -> None:
    quote = named_instance_quote(
        scripted_client(wire({**OFFER, field: None})), 71, NEED
    )
    missing = (
        quote.bandwidth.inbound
        if field == "inet_down_cost"
        else quote.bandwidth.outbound
    )
    assert missing is RateAvailability.UNKNOWN
    assert quote.ineligible_reason == "unpublished or invalid price terms"


def test_volume_machine_filter_precedes_limit_and_rechecks_response() -> None:
    transport = wire({**OFFER, "machine_id": 91}, OFFER)
    quotes = instance_quotes(
        scripted_client(transport), NEED, OfferFilters(), limit=1, volume_machine=90
    )
    assert [quote.extras["vast"]["machine_id"] for quote in quotes] == [90]
    query = json.loads(transport.requests[0].body or b"{}")
    assert (query["machine_id"], query["allocated_storage"], query["limit"]) == (
        {"eq": 90},
        64,
        1,
    )
