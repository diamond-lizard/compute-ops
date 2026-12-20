#!/usr/bin/env python3
# Check a volume capacity's two live rates against the accepted ones and each other.
"""The hourly equivalent depends on the requested size, so it is checked with it."""

from decimal import Decimal
from typing import TYPE_CHECKING, Final

from compute_ops.providers.vast.rent_live import exact
from compute_ops.providers.vast.rent_terms import volume_terms
from compute_ops.providers.vast.volume_capacity import (
    StorageRateMissingError,
    offer_id,
    storage_cost,
)

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.vast.vast_payloads import Record

HOURS_PER_MONTH: Final = Decimal(720)
TOLERANCE: Final = Decimal("0.00001")


class VolumeRateChangedError(Exception):
    """Raised when the capacity on offer charges other than the accepted rates."""

    def __init__(self, handle: str, what: str, accepted: str, live: str) -> None:
        """Record which accepted volume rate differs from the one now offered."""
        self.handle = handle
        message = (
            f"volume capacity offer {handle} no longer matches the accepted "
            f"terms: {what} was accepted as {accepted} but is now {live}. "
            f"Nothing further has been sent: search again and accept the new terms"
        )
        super().__init__(message)


class VolumeQuoteInconsistentError(Exception):
    """Raised when one quote's monthly rate and hourly equivalent contradict."""

    def __init__(self, handle: str) -> None:
        """Record which capacity offer quoted rates that cannot both be right."""
        self.handle = handle
        message = (
            f"volume capacity offer {handle} quotes a monthly rate and an hourly "
            f"equivalent that disagree for the requested size. Nothing has been "
            f"rented: a contradictory quote is never accepted"
        )
        super().__init__(message)


def consistent(monthly: Decimal, hourly: Decimal, size_gb: int) -> bool:
    """Return whether 720 x hourly matches monthly x size within 0.001%."""
    if monthly == 0 or hourly == 0:
        return monthly == hourly
    expected = monthly * size_gb
    return abs(HOURS_PER_MONTH * hourly - expected) <= TOLERANCE * expected


def check_rates(chosen: Record, quote: Quote) -> None:
    """Refuse capacity whose rates differ from the accepted ones or each other."""
    accepted = volume_terms(quote)
    hourly = chosen.get("storage_total_cost")
    if isinstance(hourly, bool) or not isinstance(hourly, int | float) or hourly < 0:
        raise StorageRateMissingError(offer_id(chosen))
    monthly, per_hour = exact(storage_cost(chosen)), exact(hourly)
    pairs = (
        ("monthly unit rate", accepted.price_per_gb_month, monthly),
        ("quoted hourly equivalent", accepted.quoted_hourly, per_hour),
    )
    for what, agreed, live in pairs:
        if agreed != live:
            raise VolumeRateChangedError(quote.handle, what, f"{agreed:f}", f"{live}")
    if monthly is None or per_hour is None or monthly < 0:
        raise StorageRateMissingError(offer_id(chosen))
    if not consistent(monthly, per_hour, accepted.requested_gb):
        raise VolumeQuoteInconsistentError(quote.handle)
