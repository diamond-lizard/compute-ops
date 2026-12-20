#!/usr/bin/env python3
# Drive public search decisions through scripted Vast read-only endpoints.
"""A compatible quote must survive filtering even when the limit is one."""

import json

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from market_cases import MARKET, NEED, vast_capacity, vast_row, wire

from compute_ops.core.config_errors import ConfigError
from compute_ops.core.search import (
    InstanceQuery,
    search_capacity,
    search_instances,
    search_with_volume,
)
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.marketplace import VastMarketplace


def test_instance_search_applies_filters_and_disk_before_server_limit() -> None:
    transport = wire([vast_row(MARKET[1])])
    market = VastMarketplace(scripted_client(transport))
    (quote,) = search_instances(
        market, InstanceQuery(NEED, ("vast.verified=false",), gpu_model="GPU", limit=1)
    )
    assert quote.handle == "2"
    (request,) = transport.requests
    body = json.loads(request.body or b"{}")
    assert (body["verified"], body["gpu_name"]) == ({"eq": False}, {"eq": "GPU"})
    assert (body["allocated_storage"], body["limit"]) == (64, 1)


def test_volume_machine_filter_precedes_limit_and_retains_compatible_quote() -> None:
    rows = [vast_row(listing) for listing in MARKET]
    transport = ScriptedTransport(
        [
            ok('{"volumes":[{"id":17,"machine_id":90}]}'),
            ok(json.dumps({"offers": rows})),
        ]
    )
    market = VastMarketplace(scripted_client(transport))
    (quote,) = search_with_volume(
        market, InstanceQuery(NEED, limit=1), ResourceId("vast", "17")
    )
    assert quote.handle == "2"
    inventory, search = transport.requests
    assert inventory.method == "GET"
    body = json.loads(search.body or b"{}")
    assert (body["machine_id"], body["limit"]) == ({"eq": 90}, 1)


@pytest.mark.parametrize("size", [8, 24])
def test_capacity_search_prices_allocation_not_capacity(size: int) -> None:
    incompatible = {**vast_capacity(MARKET[0], size), "machine_id": 91}
    transport = wire([incompatible, vast_capacity(MARKET[1], size)])
    market = VastMarketplace(scripted_client(transport))
    (quote,) = search_capacity(market, size, ("vast.machine_id=90",), limit=1)
    assert (quote.handle, quote.requested_gb, quote.capacity_gb) == ("2", size, 955)
    (request,) = transport.requests
    expected = {"allocated_storage": size, "machine_id": {"eq": 90}}
    assert json.loads(request.body or b"{}") == expected


@pytest.mark.parametrize(
    ("ref", "flags"),
    [
        (ResourceId("other", "17"), ()),
        (ResourceId("vast", "17"), ("other.location=x",)),
    ],
)
def test_invalid_volume_search_does_not_read(
    ref: ResourceId, flags: tuple[str, ...]
) -> None:
    transport = ScriptedTransport([])
    with pytest.raises(ConfigError, match=r"provider|--filter"):
        search_with_volume(
            VastMarketplace(scripted_client(transport)), InstanceQuery(NEED, flags), ref
        )
    assert not transport.requests


@pytest.mark.parametrize(
    ("payload", "detail"),
    [
        ('{"volumes":[]}', "could not be verified"),
        ('{"volumes":[{"id":17}]}', "placement is unavailable"),
    ],
)
def test_incomplete_volume_does_not_trigger_search(payload: str, detail: str) -> None:
    transport = ScriptedTransport([ok(payload)])
    market = VastMarketplace(scripted_client(transport))
    with pytest.raises(ConfigError, match=detail):
        search_with_volume(market, InstanceQuery(NEED), ResourceId("vast", "17"))
    (inventory,) = transport.requests
    assert inventory.method == "GET"
