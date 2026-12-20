#!/usr/bin/env python3
# Search one selected provider without choosing or purchasing a quote.
"""Validate local inputs before reading inventory or marketplace data."""

from dataclasses import dataclass, replace
from math import isfinite
from typing import TYPE_CHECKING

from compute_ops.core.config_errors import ConfigError
from compute_ops.providers.base.provider_observation import CompleteNegative, ExactMatch

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.marketplace import Marketplace, VolumeMarketplace
    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote


def _positive(value: int, field: str) -> None:
    if isinstance(value, bool) or value <= 0:
        message = f"{field} must be a positive integer"
        raise ConfigError(message)


def _requirement(need: Requirement, limit: int) -> None:
    _positive(need.gpu_count, "gpu_count")
    _positive(need.disk_gb, "disk_gb")
    _positive(limit, "limit")
    vram = need.vram_per_gpu_gb
    if isinstance(vram, bool) or not isfinite(vram) or vram <= 0:
        message = "min_gpu_ram_gb must be finite and positive"
        raise ConfigError(message)


def _volume(market: VolumeMarketplace, ref: ResourceId) -> VolumeInfo:
    observed = market.get_volume(ref)
    if isinstance(observed, ExactMatch) and observed.value.ref == ref:
        return observed.value
    reason = "could not be verified"
    if isinstance(observed, CompleteNegative):
        reason = "was not found"
    message = f"volume {ref.provider}:{ref.native_id} {reason}"
    raise ConfigError(message)


@dataclass(frozen=True, slots=True)
class InstanceQuery:
    """Local requirements, narrowing, and result bound for either instance search."""

    need: Requirement
    raw_filters: Sequence[str] = ()
    gpu_model: str | None = None
    limit: int = 100


def search_instances(market: Marketplace, query: InstanceQuery) -> Sequence[Quote]:
    """Read quotes at the requested disk allocation without selecting one."""
    _requirement(query.need, query.limit)
    filters = market.validate_filters(query.raw_filters, volume_offers=False)
    return market.search(
        query.need, replace(filters, gpu_model=query.gpu_model), limit=query.limit
    )


def search_with_volume(
    market: VolumeMarketplace, query: InstanceQuery, ref: ResourceId
) -> Sequence[Quote]:
    """Observe a matching live volume before asking for compatible quotes."""
    _requirement(query.need, query.limit)
    if ref.provider != market.name:
        message = "volume provider must match the search provider"
        raise ConfigError(message)
    filters = market.validate_filters(query.raw_filters, volume_offers=False)
    volume = _volume(market, ref)
    return market.search(
        query.need,
        replace(filters, gpu_model=query.gpu_model),
        limit=query.limit,
        volume=volume,
    )


def search_capacity(
    market: VolumeMarketplace,
    size_gb: int,
    raw_filters: Sequence[str] = (),
    *,
    limit: int = 100,
) -> Sequence[VolumeQuote]:
    """Read offers at the exact requested allocation, never create a volume."""
    _positive(size_gb, "new_volume_gb")
    _positive(limit, "limit")
    filters = market.validate_filters(raw_filters, volume_offers=True)
    return market.search_volume_offers(filters, size_gb, limit=limit)
