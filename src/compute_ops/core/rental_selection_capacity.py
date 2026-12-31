#!/usr/bin/env python3
# Copy, compare and price provider evidence without trusting aliases or labels.
"""Quotes are copied on arrival, rates keep their units, levels never downgrade."""

from dataclasses import dataclass, fields, replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.rental_selection_types import Refusal, refuse
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.terms import Quote, VolumeTerms
from compute_ops.providers.base.provider_inventory import VerificationLevel
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.core.state.rental import Attachment
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_quotes import Quote as Offer
    from compute_ops.providers.base.provider_quotes import VolumeQuote

HOURLY: Final = "hour"
MISSING: Final = object()


@dataclass(frozen=True, slots=True)
class Confirmed:
    """A fresh volume the provider confirmed, and the rental that created it."""

    volume: ResourceId
    rental_id: str


LEVELS: Final = tuple(VerificationLevel)
NEED: Final = {
    MountLevel.ATTACHMENT: VerificationLevel.ATTACHMENT_AND_MOUNT,
    MountLevel.EXACT: VerificationLevel.EXACT_IDENTITY,
}


def frozen[T: (Offer, VolumeQuote, VolumeInfo)](value: T) -> T:
    """Copy provider evidence so a later change to the provider's mappings is inert."""
    return replace(value, extras={b: dict(f) for b, f in value.extras.items()})


def _facts(q: Offer | VolumeQuote, volatile: frozenset[str]) -> dict[str, object]:
    facts = {f.name: getattr(q, f.name) for f in fields(q) if f.name != "extras"}
    extras = {f"{b}.{k}": v for b, d in q.extras.items() for k, v in d.items()}
    return facts | {k: v for k, v in extras.items() if k not in volatile}


def require_same(
    what: str,
    old: Offer | VolumeQuote,
    new: Offer | VolumeQuote,
    volatile: frozenset[str],
) -> None:
    """Refuse any difference except fields the adapter declares purely cosmetic."""
    before, after = _facts(old, volatile), _facts(new, volatile)
    keys = before.keys() | after.keys()
    names = sorted(k for k in keys if before.get(k, MISSING) != after.get(k, MISSING))
    if names:
        refuse(Refusal.CHANGED, f"{what} changed ({', '.join(names)}); nothing sent")


def required_level(
    declared: VerificationLevel, att: Attachment, floor: VerificationLevel | None
) -> VerificationLevel:
    """Return the provider's level if it meets the policy and any accepted level."""
    wanted = max(NEED[att.level], floor or NEED[att.level], key=LEVELS.index)
    if LEVELS.index(declared) < LEVELS.index(wanted):
        refuse(Refusal.VOLUME, f"verified only as {declared.value}, not {wanted.value}")
    return declared


def volume_terms(offer: VolumeQuote, size_gb: int, currency: str) -> Quote:
    """Validate a capacity offer's rates and allocation against the instance."""
    rate, hourly, room = offer.storage_rate, offer.quoted_hourly, offer.capacity_gb
    if offer.ineligible_reason is not None or offer.requested_gb != size_gb:
        refuse(Refusal.VOLUME, "capacity offer is ineligible for the requested size")
    if room is None or room < size_gb:
        refuse(Refusal.VOLUME, "capacity offer lacks room for the requested size")
    if not isinstance(rate, PublishedRate) or hourly is None:
        refuse(Refusal.VOLUME, "capacity offer lacks a rate or quoted hourly total")
    if (rate.unit, hourly.unit) != ("GB/month", HOURLY):
        refuse(Refusal.VOLUME, "capacity rates must be per GB/month and per hour")
    if {rate.currency, hourly.currency} != {currency}:
        refuse(Refusal.VOLUME, "volume rates must use the instance currency")
    terms = VolumeTerms(size_gb, rate.amount, hourly.amount)
    return Quote(offer.handle, currency, terms)


def new_size(request: RentalSelection) -> int:
    """Return the positive size a fresh volume needs."""
    size = request.new_volume_gb
    if size is None or isinstance(size, bool) or size < 1:
        refuse(Refusal.INPUT, "a new volume needs a positive size in GiB")
    return size
