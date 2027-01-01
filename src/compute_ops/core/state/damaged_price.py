#!/usr/bin/env python3
# Tolerate a damaged saved volume price on read, and name it wherever it is shown.
"""Only the two saved volume rates may be unknown; the record is never rewritten."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.damaged_record import UnreadableRecordError
from compute_ops.core.state.terms import VolumeTerms
from compute_ops.core.state.values import decode_amount, required_price

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.state.terms import Quote

DAMAGED_PRICE: Final = "unknown (the saved price is damaged)"


def saved_price(stored: object) -> Decimal | None:
    """Return a stored volume rate, or None when the stored value is damaged."""
    try:
        return required_price(decode_amount(stored))
    except ValueError, TypeError:
        return None


def unreadable_terms(attempt_id: str | None) -> UnreadableRecordError:
    """Name the attempt whose accepted terms cannot be read."""
    message = f"The accepted terms of creation attempt {attempt_id} cannot be read"
    return UnreadableRecordError(message)


def require_priced(quote: Quote | None, attempt_id: str | None) -> None:
    """Refuse a damaged volume rate where a restore preflight must count a gap."""
    if quote is None or not isinstance(terms := quote.terms, VolumeTerms):
        return
    if terms.price_per_gb_month is None or terms.quoted_hourly is None:
        raise unreadable_terms(attempt_id)
