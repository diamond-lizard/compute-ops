#!/usr/bin/env python3
# Build quotes, volumes and rates for selection tests from plain values.
"""Every builder takes field replacements; none of them touches a provider."""

from base64 import b64encode
from dataclasses import replace
from decimal import Decimal

from compute_ops.core.state.rental import Attachment, MountLevel, Rental
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_filters import Requirement
from compute_ops.providers.base.provider_inventory import VolumeInfo
from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote
from compute_ops.providers.base.provider_rates import (
    BandwidthRates,
    PublishedRate,
    RateAvailability,
)

PROVIDER = "vast"
EXISTING = ResourceId(PROVIDER, "9")
NEED = Requirement(gpu_count=1, vram_per_gpu_gb=21.0, disk_gb=64)
POLICY = Rental(
    prefix="compute_ops",
    create_limit=2,
    cleanup_limit=3,
    cleanup_wait_s=30,
    readiness_timeout_s=600,
)


def mounted(
    level: MountLevel = MountLevel.EXACT, existing: ResourceId | None = None
) -> Rental:
    """Return the policy mounting ``existing``, or fresh storage when it is None."""
    return replace(POLICY, attachment=Attachment("/data", level, 120, existing))


def rate(amount: str, unit: str, currency: str = "USD") -> PublishedRate:
    """Return a published rate, keeping zero and units exactly as given."""
    return PublishedRate(amount=Decimal(amount), currency=currency, unit=unit)


def key(seed: str, comment: str = "operator") -> str:
    """Return a well-formed OpenSSH public key line for a seed."""
    kind, body = b"ssh-ed25519", seed.encode()
    blob = len(kind).to_bytes(4) + kind + len(body).to_bytes(4) + body
    return f"ssh-ed25519 {b64encode(blob).decode()} {comment}"


def offer(**changes: object) -> Quote:
    """Return the named instance quote with any field replaced."""
    details = {"machine_id": 20, "disk_space": Decimal(500), "reliability": 0.98}
    inbound, outbound = rate("0.01", "GB"), RateAvailability.NOT_APPLICABLE
    quote = Quote(
        provider=PROVIDER,
        handle="77",
        gpu_model="RTX 4090",
        gpu_count=1,
        vram_per_gpu_gb=24.0,
        hourly_price=rate("0.4", "hour"),
        interruptible=False,
        bandwidth=BandwidthRates(inbound=inbound, outbound=outbound),
        extras={"vast": details},
    )
    return replace(quote, **changes)  # type: ignore[arg-type]


def capacity(**changes: object) -> VolumeQuote:
    """Return fresh volume capacity at the requested allocation."""
    quote = VolumeQuote(
        provider=PROVIDER,
        handle="333",
        capacity_gb=4096,
        requested_gb=128,
        storage_rate=rate("0.045", "GB/month"),
        extras={"vast": {"machine_id": 20}},
        quoted_hourly=rate("0.008", "hour"),
    )
    return replace(quote, **changes)  # type: ignore[arg-type]


def volume(**changes: object) -> VolumeInfo:
    """Return a live, unattached volume whose label is hidden."""
    info = VolumeInfo(
        ref=EXISTING,
        label=None,
        state="active",
        size_gb=128,
        attached_instances=(),
        extras={},
    )
    return replace(info, **changes)  # type: ignore[arg-type]
