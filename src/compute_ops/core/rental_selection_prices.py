#!/usr/bin/env python3
# Turn a provider's instance quote into the exact terms an operator may accept.
"""A missing, unitless or mixed-currency price refuses; a published zero is valid."""

from typing import TYPE_CHECKING

from compute_ops.core.rental_selection_capacity import HOURLY, frozen, require_same
from compute_ops.core.rental_selection_types import Refusal, refuse
from compute_ops.core.state.terms import Applicability, Bandwidth, InstanceTerms, Quote
from compute_ops.providers.base.provider_rates import PublishedRate, RateAvailability

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.rental_selection_types import PreparedRental, RentalSelection
    from compute_ops.providers.base.provider_filters import Requirement
    from compute_ops.providers.base.provider_quotes import Quote as Offer
    from compute_ops.providers.base.provider_rates import ObservedRate


def published(rate: ObservedRate, what: str) -> PublishedRate:
    """Return a published rate; omission is evidence of nothing, never a zero."""
    if not isinstance(rate, PublishedRate):
        refuse(Refusal.QUOTE, f"{what} is not published")
    return rate


def _side(rate: ObservedRate, what: str) -> Bandwidth:
    if rate is RateAvailability.NOT_APPLICABLE:
        return Bandwidth(Applicability.NOT_APPLICABLE)
    pub = published(rate, what)
    return Bandwidth(Applicability.PUBLISHED, pub.amount, pub.unit)


def instance_terms(offer: Offer, need: Requirement) -> Quote:
    """Validate suitability and complete rates, returning the terms to accept."""
    if offer.ineligible_reason is not None:
        refuse(
            Refusal.QUOTE, f"instance offer is ineligible: {offer.ineligible_reason}"
        )
    short = offer.gpu_count < need.gpu_count
    if offer.interruptible or short or offer.vram_per_gpu_gb < need.vram_per_gpu_gb:
        refuse(Refusal.QUOTE, "instance offer must be on-demand with the required GPUs")
    hourly = published(offer.hourly_price, "hourly rate")
    inbound = _side(offer.bandwidth.inbound, "inbound bandwidth rate")
    outbound = _side(offer.bandwidth.outbound, "outbound bandwidth rate")
    rates = (offer.bandwidth.inbound, offer.bandwidth.outbound)
    seen = {hourly.currency} | {
        r.currency for r in rates if isinstance(r, PublishedRate)
    }
    if hourly.unit != HOURLY or len(seen) != 1:
        refuse(Refusal.QUOTE, "rates must be per hour in one currency")
    terms = InstanceTerms(need.disk_gb, hourly.amount, inbound, outbound)
    return Quote(offer.handle, hourly.currency, terms)


def live_quote(
    get_quote: Callable[[str, Requirement], Offer],
    request: RentalSelection,
    accepted: PreparedRental | None,
    volatile: frozenset[str],
) -> tuple[Offer, Quote]:
    """Read the named quote; accepted terms must come back unchanged."""
    ref = request.instance
    offer = frozen(get_quote(ref.native_id, request.need))
    if (offer.provider, offer.handle) != (ref.provider, ref.native_id):
        refuse(
            Refusal.QUOTE,
            "provider answered with a different instance offer than named",
        )
    if accepted is not None:
        require_same("instance offer", accepted.offer, offer, volatile)
    terms = instance_terms(offer, request.need)
    if accepted is not None and terms != accepted.terms:
        refuse(Refusal.CHANGED, "accepted rates, units or allocation changed")
    return offer, terms
