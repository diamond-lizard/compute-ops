#!/usr/bin/env python3
# Render neutral marketplace examples through independent backend inputs.
"""Keep the cases independent of Vast IDs, disk field names and pricing layout."""

import json
from typing import TYPE_CHECKING

from fake_market import Listing
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.base.provider_filters import Requirement

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


NEED = Requirement(gpu_count=1, vram_per_gpu_gb=16, disk_gb=64)
REGION = "east"
MARKET = (Listing(1, "west", 955), Listing(2, REGION, 955))


def wire(rows: Sequence[Mapping[str, object]]) -> ScriptedTransport:
    """Provide one read-only response; a second dispatch is unexpected."""
    return ScriptedTransport([ok(json.dumps({"offers": rows}))])


def vast_row(listing: Listing) -> dict[str, object]:
    """Encode a Vast GPU offer at a machine rather than a region."""
    return {
        "id": listing.index,
        "ask_contract_id": listing.index,
        "machine_id": 90 if listing.region == REGION else 91,
        "gpu_name": "GPU",
        "num_gpus": 1,
        "gpu_ram": 16384,
        "disk_space": listing.capacity,
        "is_bid": False,
        "dph_total": 1,
        "inet_down_cost": 0,
        "inet_up_cost": 2,
    }


def vast_capacity(listing: Listing, size: int) -> dict[str, object]:
    """Vast publishes both a rate and a total for the actual requested size."""
    return {
        "id": listing.index,
        "machine_id": 90,
        "disk_space": listing.capacity,
        "storage_cost": 90,
        "storage_total_cost": size / 8,
    }
