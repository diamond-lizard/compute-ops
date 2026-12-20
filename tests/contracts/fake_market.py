#!/usr/bin/env python3
# Model placement by data center without any machine identifiers.
"""Independent fake marketplace priced at the requested allocation."""

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote
from compute_ops.providers.base.provider_rates import BandwidthRates, PublishedRate

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_filters import Requirement


def _rate(amount: int, unit: str) -> PublishedRate:
    return PublishedRate(amount=Decimal(amount), currency="USD", unit=unit)


@dataclass(frozen=True, slots=True)
class Listing:
    """One listing sold in a region, with no machine affinity."""

    index: int
    region: str
    capacity: int

    def quote(self, need: Requirement) -> Quote:
        """Use an opaque handle and retain its placement separately."""
        reason = None if need.disk_gb <= self.capacity else "insufficient disk"
        return Quote(
            provider="testcloud",
            handle=f"gpu_offer:{self.index}",
            gpu_model="GPU",
            gpu_count=1,
            vram_per_gpu_gb=16,
            hourly_price=_rate(1, "hour"),
            interruptible=False,
            bandwidth=BandwidthRates(),
            extras={"testcloud": {"region": self.region}},
            ineligible_reason=reason,
        )


def regional_quotes(
    listings: tuple[Listing, ...],
    need: Requirement,
    *,
    region: str,
    limit: int,
) -> list[Quote]:
    """Filter by attachment placement before limiting the results."""
    return [listing.quote(need) for listing in listings if listing.region == region][
        :limit
    ]


def named_quote(listings: tuple[Listing, ...], handle: str, need: Requirement) -> Quote:
    """Recheck exactly one handle; reject missing or contradictory evidence."""
    matches = [
        listing for listing in listings if f"gpu_offer:{listing.index}" == handle
    ]
    if len(matches) != 1:
        raise LookupError(handle)
    return matches[0].quote(need)


def regional_capacity(listing: Listing, size: int) -> VolumeQuote:
    """Quote a capacity allocation, not an existing resource."""
    return VolumeQuote(
        provider="testcloud",
        handle=f"disk_offer:{listing.index}",
        capacity_gb=listing.capacity,
        requested_gb=size,
        storage_rate=_rate(90, "GB/month"),
        extras={"testcloud": {"region": listing.region}},
    )
