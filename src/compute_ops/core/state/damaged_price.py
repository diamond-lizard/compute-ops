#!/usr/bin/env python3
# Tolerate a damaged saved price on read, and name it wherever it is shown.
"""Only accepted rates may be unknown; the record is never rewritten."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.damaged_record import UnreadableRecordError
from compute_ops.core.state.terms import Applicability, VolumeTerms
from compute_ops.core.state.values import decode_amount, required_price

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.state.terms import InstanceTerms, Quote

DAMAGED_PRICE: Final = "unknown (the saved price is damaged)"


def saved_price(stored: object) -> Decimal | None:
    """Return a stored accepted rate, or None when the stored value is damaged."""
    try:
        return required_price(decode_amount(stored))
    except ValueError, TypeError:
        return None


def hourly_text(rate: Decimal | None, currency: str) -> str:
    """Spell an accepted hourly price, or say that the saved one is damaged."""
    return DAMAGED_PRICE if rate is None else f"{rate} {currency}/hour"


def unreadable_terms(attempt_id: str | None) -> UnreadableRecordError:
    """Name the attempt whose accepted terms cannot be read."""
    message = f"The accepted terms of creation attempt {attempt_id} cannot be read"
    return UnreadableRecordError(message)


def damaged_rates(terms: InstanceTerms) -> list[str]:
    """Name the rates which are unknown because the saved value is damaged."""
    sides = (("inbound_rate", terms.inbound), ("outbound_rate", terms.outbound))
    unknown = ["hourly_rate"] if terms.hourly_rate is None else []
    return unknown + [
        name
        for name, side in sides
        if side.mode is Applicability.PUBLISHED and side.rate is None
    ]


def require_priced(quote: Quote | None, attempt_id: str | None) -> None:
    """Refuse a damaged rate where a restore preflight must count a gap."""
    if quote is None:
        return
    terms = quote.terms
    if isinstance(terms, VolumeTerms):
        damaged = terms.price_per_gb_month is None or terms.quoted_hourly is None
    else:
        damaged = bool(damaged_rates(terms))
    if damaged:
        raise unreadable_terms(attempt_id)
