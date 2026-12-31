#!/usr/bin/env python3
# Render the exact terms an operator is asked to accept, without computing any.
"""Every figure prints as quoted with its unit; a missing one says so."""

from decimal import Decimal
from typing import TYPE_CHECKING, Final

from compute_ops.core.rental_selection_existing import NOT_PUBLISHED, existing_lines
from compute_ops.providers.base.provider_inventory import VerificationLevel
from compute_ops.providers.base.provider_rates import PublishedRate, RateAvailability

if TYPE_CHECKING:
    from compute_ops.core.rental_selection_types import PreparedRental, VolumeChoice
    from compute_ops.providers.base.provider_quotes import ProviderDetails, VolumeQuote
    from compute_ops.providers.base.provider_rates import ObservedRate

LEVELS: Final = {
    VerificationLevel.EXACT_IDENTITY: "exact identity, matched to the volume ID",
    VerificationLevel.ATTACHMENT_AND_MOUNT: (
        "attachment and mount only; the mount cannot be tied to the exact volume"
    ),
    VerificationLevel.UNSUPPORTED: "unsupported",
}


def _value(value: object) -> str:
    if value is None:
        return NOT_PUBLISHED
    return f"{value:f}" if isinstance(value, Decimal) else str(value)


def extras(details: ProviderDetails) -> list[str]:
    """Return every provider field as a sorted `<provider>.<name>: <value>` line."""
    return [
        f"{block}.{name}: {_value(value)}"
        for block, fields in sorted(details.items())
        for name, value in sorted(fields.items())
    ]


def _rate(rate: ObservedRate | None) -> str:
    if isinstance(rate, PublishedRate):
        return f"{rate.amount:f} {rate.currency}/{rate.unit}"
    return (
        "not applicable" if rate is RateAvailability.NOT_APPLICABLE else NOT_PUBLISHED
    )


def _capacity(offer: VolumeQuote) -> list[str]:
    host = NOT_PUBLISHED if offer.capacity_gb is None else f"{offer.capacity_gb} GiB"
    return [
        (
            f"New volume from offer {offer.provider}:{offer.handle}: "
            f"allocation {offer.requested_gb} GiB"
        ),
        f"Volume host capacity (separate from the allocation): {host}",
        f"Volume unit rate: {_rate(offer.storage_rate)}",
        (
            f"Volume quoted hourly equivalent: {_rate(offer.quoted_hourly)} "
            "(the same storage charge, not additional)"
        ),
        *extras(offer.extras),
        "Cleanup: on failure this rental may destroy the new volume it created",
    ]


def _volume(path: str, choice: VolumeChoice | None) -> list[str]:
    if choice is None:
        return ["Volume: none; no persistent volume will be attached"]
    lines = [f"Mount path: {path}", f"Verification: {LEVELS[choice.level]}"]
    if choice.offer is not None:
        lines += _capacity(choice.offer)
    if choice.attach is not None:
        name = f"{choice.attach.provider}:{choice.attach.native_id}"
        lines += [f"Volume {name} will be attached", *existing_lines(choice)]
        lines.append("Cleanup: never deletes it")
    return lines + [f"Warning: {warning}" for warning in choice.warnings]


def describe(prepared: PreparedRental) -> tuple[str, ...]:
    """Return the lines an operator reads before accepting this rental."""
    request, offer = prepared.request, prepared.offer
    ref, attach = request.instance, request.policy.attachment
    return (
        (
            f"Offer {ref.provider}:{ref.native_id}: {offer.gpu_count} x "
            f"{offer.gpu_model}, {offer.vram_per_gpu_gb:g} GB per GPU"
        ),
        f"Hourly rate: {_rate(offer.hourly_price)}",
        f"Bandwidth in: {_rate(offer.bandwidth.inbound)}",
        f"Bandwidth out: {_rate(offer.bandwidth.outbound)}",
        f"Disk allocation requested: {request.need.disk_gb} GiB",
        f"Image: {request.image}",
        *extras(offer.extras),
        *_volume("" if attach is None else attach.path, prepared.volume),
    )
