#!/usr/bin/env python3
# Drive exact offer identity and placement through the two different markets.
"""Region or machine compatibility must precede the limit, not replace consent."""

import json

import pytest
from fake_client import scripted_client
from fake_market import named_quote, regional_capacity, regional_quotes
from market_cases import MARKET, NEED, REGION, vast_capacity, vast_row, wire

from compute_ops.providers.vast.capacity_quotes import named_capacity_quote
from compute_ops.providers.vast.instance_quote_search import (
    instance_quotes,
    named_instance_quote,
)
from compute_ops.providers.vast.offer_query import OfferFilters
from compute_ops.providers.vast.offer_validation import OfferGoneError
from compute_ops.providers.vast.vast_errors import MalformedResponseError


def test_placement_precedes_limit_for_region_and_machine() -> None:
    (fake,) = regional_quotes(MARKET, NEED, region=REGION, limit=1)
    transport = wire([vast_row(listing) for listing in MARKET])
    (vast,) = instance_quotes(
        scripted_client(transport), NEED, OfferFilters(), limit=1, volume_machine=90
    )
    assert (fake.handle, vast.handle) == ("gpu_offer:2", "2")
    assert fake.ineligible_reason is vast.ineligible_reason is None
    (request,) = transport.requests
    body = json.loads(request.body or b"{}")
    assert (body["machine_id"], body["limit"], body["allocated_storage"]) == (
        {"eq": 90},
        1,
        64,
    )


@pytest.mark.parametrize("indices", [(0,), (1, 1), ()])
def test_named_recheck_never_substitutes_another_quote(
    indices: tuple[int, ...],
) -> None:
    rows = tuple(MARKET[index] for index in indices)
    with pytest.raises(LookupError):
        named_quote(rows, "gpu_offer:2", NEED)
    transport = wire([vast_row(listing) for listing in rows])
    with pytest.raises(MalformedResponseError if rows else OfferGoneError):
        named_instance_quote(scripted_client(transport), 2, NEED)
    (request,) = transport.requests
    assert json.loads(request.body or b"{}") == {
        "ask_contract_id": {"eq": 2},
        "allocated_storage": 64,
        "limit": 5,
    }


@pytest.mark.parametrize("size", [8, 24])
def test_named_capacity_uses_requested_size_not_total_available(size: int) -> None:
    listing = MARKET[1]
    fake = regional_capacity(listing, size)
    transport = wire([vast_capacity(listing, size)])
    vast = named_capacity_quote(scripted_client(transport), size, machine=90, offer=2)
    assert (fake.handle, vast.handle) == ("disk_offer:2", "2")
    assert fake.requested_gb == vast.requested_gb == size
    assert fake.capacity_gb == vast.capacity_gb == 955
    (request,) = transport.requests
    assert json.loads(request.body or b"{}") == {
        "allocated_storage": size,
        "machine_id": {"eq": 90},
    }
