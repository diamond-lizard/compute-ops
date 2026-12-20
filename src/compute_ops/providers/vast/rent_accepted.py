#!/usr/bin/env python3
# Render the accepted terms and the live offer fields for the rental summary.
"""Accepted values print as exact decimals; live provider fields print as read."""

from typing import TYPE_CHECKING

from compute_ops.core.state.terms import InstanceTerms, VolumeTerms
from compute_ops.providers.vast.rent_live import accepted_rate, shown
from compute_ops.providers.vast.rent_terms import volume_gb

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Bandwidth, Quote
    from compute_ops.providers.vast.offers import Offer
    from compute_ops.providers.vast.rent_terms import RentalTerms


def describe_accepted(terms: RentalTerms, *, creates: bool) -> list[str]:
    """Return the lines stating the terms that will be recorded as accepted."""
    lines = ["Accepted terms, recorded as agreed:"]
    lines += instance_lines(terms.instance)
    if creates and terms.volume is not None:
        lines += volume_lines(terms.volume)
    return lines


def instance_lines(quote: Quote) -> list[str]:
    """Return the accepted instance rate, allocation and bandwidth in each direction."""
    accepted = quote.terms
    if not isinstance(accepted, InstanceTerms):
        return []
    return [
        (
            f"  instance {quote.handle}: ${accepted.hourly_rate:f}/hour for "
            f"{accepted.disk_gb}GB disk, with no ceiling enforced and no "
            f"automatic shutdown; it runs until you destroy it"
        ),
        f"  bandwidth in: {bandwidth_text(accepted.inbound)}",
        f"  bandwidth out: {bandwidth_text(accepted.outbound)}",
    ]


def bandwidth_text(side: Bandwidth) -> str:
    """Return one direction's accepted rate per unit, or that none applies."""
    rate = accepted_rate(side)
    return shown(rate) if rate is None else f"${rate:f}/{side.unit}"


def volume_lines(quote: Quote) -> list[str]:
    """Return a fresh volume's accepted handle, allocation and both rates."""
    accepted = quote.terms
    if not isinstance(accepted, VolumeTerms):
        return []
    return [
        f"  volume capacity {quote.handle}: allocation {volume_gb(quote)}GB",
        f"  volume unit rate: ${accepted.price_per_gb_month:f}/GB/month",
        (
            f"  volume quoted hourly equivalent: ${accepted.quoted_hourly:f}/hour "
            f"(the same storage charge, not additional to the monthly rate)"
        ),
    ]


def describe_live(offer: Offer) -> str:
    """Return the live offer fields as provider-qualified names and values."""
    down = "n/p" if offer.inet_down_cost is None else repr(offer.inet_down_cost)
    up = "n/p" if offer.inet_up_cost is None else repr(offer.inet_up_cost)
    return (
        f"Live offer: vast.dph_total: {offer.price_per_hour!r}; "
        f"vast.inet_down_cost: {down}; vast.inet_up_cost: {up}"
    )
