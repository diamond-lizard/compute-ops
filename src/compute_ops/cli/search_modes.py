#!/usr/bin/env python3
# Imported by compute_ops.cli.search_run once a market is open.
"""Run one resolved search and describe the request it answers."""

from typing import TYPE_CHECKING

from compute_ops.cli.search_capacity import volume_listing
from compute_ops.cli.search_quotes import quote_listing
from compute_ops.config.search_inputs import CapacitySearch
from compute_ops.core.search import (
    InstanceQuery,
    search_capacity,
    search_instances,
    search_with_volume,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.cli.search_listing import Listing
    from compute_ops.config.search_inputs import InstanceSearch
    from compute_ops.providers.base.marketplace import VolumeMarketplace


def _capacity(
    market: VolumeMarketplace, found: CapacitySearch, filters: Sequence[str]
) -> Listing:
    request = {
        "provider": market.name,
        "new_volume_gb": found.size_gb,
        "filters": list(filters),
    }
    return volume_listing(request, search_capacity(market, found.size_gb, filters))


def _instances(
    market: VolumeMarketplace, found: InstanceSearch, filters: Sequence[str]
) -> Listing:
    need, volume = found.requirement, found.volume
    query = InstanceQuery(need, filters, found.filters.gpu_name)
    request = {
        "provider": market.name,
        "gpu_count": need.gpu_count,
        "min_gpu_ram_gb": need.vram_per_gpu_gb,
        "disk_gb": need.disk_gb,
        "gpu_model": query.gpu_model,
        "volume": None if volume is None else f"{volume.provider}:{volume.native_id}",
        "filters": list(filters),
    }
    if volume is None:
        return quote_listing(request, search_instances(market, query))
    return quote_listing(request, search_with_volume(market, query, volume))


def find_offers(
    market: VolumeMarketplace,
    found: InstanceSearch | CapacitySearch,
    filters: Sequence[str],
) -> Listing:
    """Search the mode the settings were resolved for; nothing is reserved."""
    if isinstance(found, CapacitySearch):
        return _capacity(market, found, filters)
    return _instances(market, found, filters)
