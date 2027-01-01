#!/usr/bin/env python3
# Present a historical attempt's accepted terms apart from the live exposure.
"""Stored rates are quoted exactly, zero included; live rates never stand in."""

from typing import TYPE_CHECKING

from compute_ops.core.state.damaged_price import DAMAGED_PRICE, hourly_text
from compute_ops.core.state.terms import Applicability, InstanceTerms, VolumeTerms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.adoption_types import AdoptRequest, Exposure
    from compute_ops.core.state.adoption_lookup import Candidate
    from compute_ops.core.state.terms import Bandwidth, Quote

NONE = "none; a manual adoption has no accepted terms and live rates never stand in"


def _band(name: str, band: Bandwidth, currency: str) -> str:
    """Spell one traffic direction: its stored rate, or that it does not apply."""
    if band.mode is not Applicability.PUBLISHED:
        return f"{name} not applicable"
    if band.rate is None:
        return f"{name} {DAMAGED_PRICE}"
    return f"{name} {band.rate} {currency}/{band.unit}"


def _storage(amount: Decimal | None, unit: str) -> str:
    """Spell one stored volume rate, or say that it is damaged."""
    return f"storage {DAMAGED_PRICE if amount is None else f'{amount} {unit}'}"


def _rates(quote: Quote) -> list[str]:
    """List every stored rate of the quote in its own unit, never converted."""
    terms, cur = quote.terms, quote.currency
    if isinstance(terms, InstanceTerms):
        return [
            f"compute {hourly_text(terms.hourly_rate, cur)}",
            _band("inbound", terms.inbound, cur),
            _band("outbound", terms.outbound, cur),
            f"disk {terms.disk_gb} GiB",
        ]
    return [
        _storage(terms.price_per_gb_month, f"{cur}/GB-month"),
        _storage(terms.quoted_hourly, f"{cur}/hour"),
        f"size bought {terms.requested_gb} GiB",
    ]


def accepted(found: Candidate) -> str:
    """Return the attempt's stored accepted terms, or that there are none."""
    quote = found.quote
    if quote is None:
        return NONE
    where = f"offer {quote.handle}, attempt {found.attempt_id}; this resource only"
    return f"{'; '.join(_rates(quote))} ({where})"


def listed_lines(
    found: Candidate, request: AdoptRequest, exposure: Exposure
) -> list[str]:
    """Show a volume's listed size beside the size bought, warning on a difference."""
    if request.kind is not ResourceKind.VOLUME:
        return []
    size = exposure.size_gb
    shown = "unknown" if size is None or size < 1 else f"{size} GiB"
    name = request.identity.provider.capitalize()
    lines = [f"  Listed by {name} now: size {shown}"]
    terms = None if found.quote is None else found.quote.terms
    if size and isinstance(terms, VolumeTerms) and size != terms.requested_gb:
        lines.append(
            f"  Warning: {name} lists this volume with {size} GiB now, "
            f"not the {terms.requested_gb} GiB bought"
        )
    return lines


def current(exposure: Exposure) -> str:
    """State the charges the provider shows now, or that it showed none."""
    if exposure.hourly is None:
        return "unknown; the provider showed no rate for it"
    unit = exposure.currency or "(currency not reported)"
    return f"{exposure.hourly} {unit} per hour as shown now, not the accepted terms"
