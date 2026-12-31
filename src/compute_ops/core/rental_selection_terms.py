#!/usr/bin/env python3
# Imported by volume selection: validate a capacity offer into accepted terms.
"""Rates keep their units; the machine asked for is part of the terms."""

from typing import TYPE_CHECKING

from compute_ops.core.quote_machine import quote_machine
from compute_ops.core.rental_selection_capacity import HOURLY
from compute_ops.core.rental_selection_types import Refusal, refuse
from compute_ops.core.state.terms import Quote, VolumeTerms
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_quotes import VolumeQuote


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
    machine = quote_machine(offer)
    if machine is None:
        refuse(Refusal.VOLUME, "capacity offer names no usable machine")
    terms = VolumeTerms(size_gb, rate.amount, hourly.amount, machine.machine_id)
    return Quote(offer.handle, currency, terms)
