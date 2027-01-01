#!/usr/bin/env python3
# Spell accepted terms and observed rates as exact JSON values.
"""Amounts are decimal strings; a missing rate is null, never zero."""

from typing import TYPE_CHECKING

from compute_ops.core.state.damaged_price import damaged_rates
from compute_ops.core.state.terms import VolumeTerms
from compute_ops.providers.base.provider_rates import PublishedRate

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Bandwidth, Quote
    from compute_ops.providers.base.provider_rates import ObservedRate


def rate_object(rate: ObservedRate) -> dict[str, object]:
    """Return an observed rate or the explicit reason it has no amount."""
    if isinstance(rate, PublishedRate):
        amount = str(rate.amount)
        return {"amount": amount, "currency": rate.currency, "unit": rate.unit}
    return {"availability": rate.value}


def _accepted(side: Bandwidth) -> dict[str, object]:
    rate = None if side.rate is None else str(side.rate)
    return {"mode": side.mode.value, "rate": rate, "unit": side.unit}


def terms_object(quote: Quote | None) -> dict[str, object] | None:
    """Return the accepted terms exactly, or null without a record of them."""
    if quote is None:
        return None
    body: dict[str, object] = {"offer": quote.handle, "currency": quote.currency}
    terms = quote.terms
    if isinstance(terms, VolumeTerms):
        prices = {
            "price_per_gb_month": terms.price_per_gb_month,
            "quoted_hourly": terms.quoted_hourly,
        }
        shown = {
            name: None if rate is None else str(rate) for name, rate in prices.items()
        }
        damaged = [name for name, rate in prices.items() if rate is None]
        marked = {"damaged": damaged} if damaged else {}
        return body | {"requested_gb": terms.requested_gb} | shown | marked
    hourly, unknown = terms.hourly_rate, damaged_rates(terms)
    return (
        body
        | {
            "disk_gb": terms.disk_gb,
            "hourly_rate": None if hourly is None else str(hourly),
            "inbound": _accepted(terms.inbound),
            "outbound": _accepted(terms.outbound),
        }
        | ({"damaged": unknown} if unknown else {})
    )
