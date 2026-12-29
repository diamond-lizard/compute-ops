#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_search.py
"""Instance search resolves flags over config and reports both output formats."""

import json
from typing import TYPE_CHECKING

from cli_search_support import ENTRY, GPU, READ, World
from cli_search_wire import BUNDLES, OFFER, VOLUMES

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_json_search_uses_flags_over_config_and_sends_every_filter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    config = {**READ, **GPU, "gpu_count": "CHANGE_ME", "gpu_model": "RTX 4090"}
    filters = (
        "vast.verified=true",
        "vast.min_reliability=0.9",
        "vast.region=DE",
        "vast.machine_id=20",
    )
    flags = [part for item in filters for part in ("--filter", item)]
    code, out, err = world.run(
        config, "--provider", "vast", "--gpu-count", "2", "--json", *flags
    )
    assert (code, err) == (0, "")
    query = world.wire.query()
    assert isinstance(query, dict)
    assert query["num_gpus"] == {"gte": 2}
    assert query["allocated_storage"] == 25
    assert query["gpu_name"] == {"eq": "RTX 4090"}
    assert query["verified"] == {"eq": True}
    assert query["reliability"] == {"gte": 0.9}
    assert query["geolocation"] == {"in": ["DE"]}
    assert query["machine_id"] == {"eq": 20}
    document = json.loads(out)
    assert document["request"]["gpu_count"] == 2
    assert document["request"]["filters"] == list(filters)
    (quote,) = document["quotes"]
    assert quote["qualified_id"] == "vast:77"
    assert quote["hourly_price"] == {"amount": "0.4", "currency": "USD", "unit": "hour"}
    assert quote["extras"]["vast"]["machine_id"] == 20
    assert quote["ineligible_reason"] is None
    assert (world.entries, world.opened, world.closed) == ([ENTRY], 1, 1)
    urls = [sent.url for sent in world.wire.requests]
    assert not [url for url in urls if "/users/" in url or "/auth/" in url]


def test_text_listing_shows_provider_fields_and_why_a_quote_is_ineligible(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    world.wire.offers = [{**OFFER, "disk_space": 10.0}]
    code, out, _ = world.run({**READ, **GPU}, "--provider", "vast")
    assert code == 0
    assert "disk_gb: 25" in out
    assert "vast.machine_id" in out
    assert "vast.location" in out
    assert "| Offer   | GPU " in out
    assert "vast:77" in out
    assert "0.4/hour USD" in out
    assert "insufficient or unverified host disk capacity" in out


def test_existing_volume_is_read_before_quotes_on_its_machine(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    world.wire.offers = [dict(OFFER), {**OFFER, "id": 78, "machine_id": 21}]
    world.wire.offers[1]["ask_contract_id"] = 78
    code, out, _ = world.run(
        {**READ, **GPU}, "--provider", "vast", "--volume", "vast:55", "--json"
    )
    assert code == 0
    assert world.wire.routes() == [VOLUMES, BUNDLES]
    query = world.wire.query()
    assert isinstance(query, dict)
    assert query["machine_id"] == {"eq": 20}
    document = json.loads(out)
    assert document["request"]["volume"] == "vast:55"
    assert [quote["id"] for quote in document["quotes"]] == ["77"]


def test_no_matching_offer_is_stated_rather_than_an_empty_table(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    world.wire.offers = []
    code, out, _ = world.run({**READ, **GPU}, "--provider", "vast")
    assert code == 0
    assert "No offers were returned." in out
