#!/usr/bin/env python3
# Define the provider-facing operations needed for read-only marketplace search.
"""Search protocols do not grant access to lifecycle mutations."""

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_filters import Filters, Requirement
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote


class Marketplace(Protocol):
    """Search one explicitly selected provider's instance market."""

    @property
    def name(self) -> str:
        """Return the stable provider key used in qualified IDs."""
        ...

    def validate_filters(self, raw: Sequence[str], *, volume_offers: bool) -> Filters:
        """Validate filters for the selected search mode without a provider call."""
        ...

    def search(
        self,
        need: Requirement,
        filters: Filters,
        *,
        limit: int,
        volume: VolumeInfo | None = None,
    ) -> Sequence[Quote]:
        """Apply volume compatibility before truncating the result."""
        ...


class VolumeMarketplace(Marketplace, Protocol):
    """Add live volume lookup and quotes for new storage capacity."""

    def get_volume(self, ref: ResourceId) -> LookupResult[VolumeInfo]:
        """Observe the exact provider-qualified volume."""
        ...

    def search_volume_offers(
        self, filters: Filters, size_gb: int, *, limit: int
    ) -> Sequence[VolumeQuote]:
        """List capacity quotes for the requested allocation."""
        ...
