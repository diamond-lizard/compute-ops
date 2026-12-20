#!/usr/bin/env python3
# Adapt Vast's read-only marketplace to the provider-neutral search contracts.
"""Translate Vast filters and placement without exposing wire fields to core."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.config_errors import ConfigError
from compute_ops.providers.base.provider_filters import Filters
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.capacity_quotes import capacity_quotes
from compute_ops.providers.vast.instance_quote_search import instance_quotes
from compute_ops.providers.vast.offer_query import OfferFilters
from compute_ops.providers.vast.search_filters import parse_search_filters
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.volume_inventory import get_volume_info

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote
    from compute_ops.providers.vast.vast_client import VastClient


def _filters(filters: Filters) -> OfferFilters:
    native = filters.provider_values.get("vast")
    if not isinstance(native, OfferFilters):
        message = "Vast search requires validated Vast filters"
        raise ConfigError(message)
    return replace(native, gpu_name=filters.gpu_model)


def _machine(volume: VolumeInfo | None) -> int | None:
    if volume is None:
        return None
    machine = volume.extras.get("vast", {}).get("machine_id")
    if type(machine) is int and machine > 0:
        return machine
    message = "Vast volume placement is unavailable"
    raise ConfigError(message)


@dataclass(frozen=True, slots=True)
class VastMarketplace:
    """Borrow an authenticated client for the two marketplace search modes."""

    client: VastClient

    @property
    def name(self) -> str:
        """Return the provider key of this marketplace."""
        return "vast"

    def validate_filters(self, raw: Sequence[str], *, volume_offers: bool) -> Filters:
        """Translate filters locally without calling the marketplace."""
        native = parse_search_filters(raw, capacity=volume_offers)
        return Filters(provider_values={"vast": native})

    def search(
        self,
        need: Requirement,
        filters: Filters,
        *,
        limit: int,
        volume: VolumeInfo | None = None,
    ) -> Sequence[Quote]:
        """Push machine and all user filters into the limited instance query."""
        message = "instance search failed"
        try:
            return instance_quotes(
                self.client,
                need,
                _filters(filters),
                limit=min(limit, 100),
                volume_machine=_machine(volume),
            )
        except VastApiError as error:
            raise ProviderCallError(error.provider_failure, message) from None

    def get_volume(self, ref: ResourceId) -> LookupResult[VolumeInfo]:
        """Read the exact live volume, preserving incomplete evidence."""
        return get_volume_info(self.client, ref)

    def search_volume_offers(
        self, filters: Filters, size_gb: int, *, limit: int
    ) -> Sequence[VolumeQuote]:
        """Price the explicit volume allocation and limit compatible results."""
        machine = _filters(filters).machine_id
        message = "capacity search failed"
        try:
            quotes = capacity_quotes(self.client, size_gb, machine=machine)
        except VastApiError as error:
            raise ProviderCallError(error.provider_failure, message) from None
        return quotes[:limit]
