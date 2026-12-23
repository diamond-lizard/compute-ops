#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_search_capacity.py
"""Capacity search prices an explicit allocation and ignores instance settings."""

import json
from typing import TYPE_CHECKING

from cli_search_support import READ, World
from cli_search_wire import ROOMS

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_json_capacity_search_ignores_instance_and_rental_settings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    config = {**READ, "new_volume_gb": 64, "gpu_count": "CHANGE_ME", "mount_path": -1}
    code, out, err = world.run(
        config,
        *("--provider", "vast", "--volume-offers", "--new-volume-gb", "8"),
        *("--filter", "vast.machine_id=20", "--json"),
    )
    assert (code, err) == (0, "")
    assert world.wire.routes() == [ROOMS]
    assert world.wire.query() == {"allocated_storage": 8, "machine_id": {"eq": 20}}
    document = json.loads(out)
    assert document["request"]["new_volume_gb"] == 8
    (offer,) = document["volume_offers"]
    assert offer["qualified_id"] == "vast:333"
    assert offer["requested_gb"] == 8
    assert offer["storage_rate"] == {
        "amount": "0.045",
        "currency": "USD",
        "unit": "GB/month",
    }
    assert offer["quoted_hourly"]["amount"] == "0.0005"
    assert offer["extras"] == {"vast": {"machine_id": 20}}
    assert offer["ineligible_reason"] is None


def test_text_capacity_listing_uses_the_configured_size(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    code, out, _ = world.run(
        {**READ, "new_volume_gb": 8}, "--provider", "vast", "--volume-offers"
    )
    assert code == 0
    assert world.wire.query() == {"allocated_storage": 8}
    assert "new_volume_gb: 8" in out
    assert "Volume offer" in out
    assert "vast:333" in out
    assert "0.045/GB/month USD" in out
    assert "vast.machine_id" in out
