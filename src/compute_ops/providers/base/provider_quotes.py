"""Marketplace quotes and create inputs, distinct from durable accepted terms."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.providers.base.identity import nonempty_text

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import PurePosixPath

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_rates import (
        BandwidthRates,
        ObservedRate,
        PublishedRate,
    )


type ProviderDetails = Mapping[str, Mapping[str, object]]


@dataclass(frozen=True, slots=True, kw_only=True)
class Quote:
    """One instance offer; disk allocation comes from the request, not the offer."""

    provider: str
    handle: str
    gpu_model: str
    gpu_count: int
    vram_per_gpu_gb: float
    hourly_price: ObservedRate
    interruptible: bool
    bandwidth: BandwidthRates
    extras: ProviderDetails
    ineligible_reason: str | None = None

    def __post_init__(self) -> None:
        """Keep the opaque handle intact, rejecting a missing identity."""
        nonempty_text(self.provider, "quote provider")
        nonempty_text(self.handle, "quote handle")


@dataclass(frozen=True, slots=True, kw_only=True)
class VolumeQuote:
    """Capacity for sale and its requested allocation, not a live volume."""

    provider: str
    handle: str
    capacity_gb: int | None
    requested_gb: int
    storage_rate: ObservedRate
    extras: ProviderDetails
    quoted_hourly: PublishedRate | None = None
    ineligible_reason: str | None = None

    def __post_init__(self) -> None:
        """Keep the opaque capacity handle distinct from a resource ID."""
        nonempty_text(self.provider, "volume quote provider")
        nonempty_text(self.handle, "volume quote handle")


@dataclass(frozen=True, slots=True, kw_only=True)
class VolumeAttachment:
    """A live volume to mount at the caller's guest path."""

    volume: ResourceId
    mount_path: PurePosixPath


@dataclass(frozen=True, slots=True, kw_only=True)
class CreateRequest:
    """Only the accepted handle and explicit allocation may drive creation."""

    handle: str
    disk_gb: int
    image: str
    attempt_label: str
    volume: VolumeAttachment | None = None
