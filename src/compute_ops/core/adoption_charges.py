#!/usr/bin/env python3
# Present a historical attempt's accepted terms apart from the live exposure.
"""Stored rates are quoted exactly, zero included; live rates never stand in."""

from typing import TYPE_CHECKING

from compute_ops.core.state.terms import Applicability, InstanceTerms

if TYPE_CHECKING:
    from compute_ops.core.adoption_types import Exposure
    from compute_ops.core.state.adoption_lookup import Candidate
    from compute_ops.core.state.terms import Bandwidth, Quote

NONE = "none; a manual adoption has no accepted terms and live rates never stand in"


def _band(name: str, band: Bandwidth, currency: str) -> str:
    """Spell one traffic direction: its stored rate, or that it does not apply."""
    if band.mode is Applicability.PUBLISHED:
        return f"{name} {band.rate} {currency}/{band.unit}"
    return f"{name} not applicable"


def _rates(quote: Quote) -> list[str]:
    """List every stored rate of the quote in its own unit, never converted."""
    terms, cur = quote.terms, quote.currency
    if isinstance(terms, InstanceTerms):
        return [
            f"compute {terms.hourly_rate} {cur}/hour",
            _band("inbound", terms.inbound, cur),
            _band("outbound", terms.outbound, cur),
            f"disk {terms.disk_gb} GiB",
        ]
    return [
        f"storage {terms.price_per_gb_month} {cur}/GB-month",
        f"storage {terms.quoted_hourly} {cur}/hour",
        f"size {terms.requested_gb} GiB",
    ]


def accepted(found: Candidate) -> str:
    """Return the attempt's stored accepted terms, or that there are none."""
    quote = found.quote
    if quote is None:
        return NONE
    where = f"offer {quote.handle}, attempt {found.attempt_id}; this resource only"
    return f"{'; '.join(_rates(quote))} ({where})"


def current(exposure: Exposure) -> str:
    """State the charges the provider shows now, or that it showed none."""
    if exposure.hourly is None:
        return "unknown; the provider showed no rate for it"
    unit = exposure.currency or "(currency not reported)"
    return f"{exposure.hourly} {unit} per hour as shown now, not the accepted terms"
