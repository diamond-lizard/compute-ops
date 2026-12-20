#!/usr/bin/env python3
# Refuse a live offer whose terms differ from the terms accepted for it.
"""The accepted terms are exact decimals; a live float is read as its shortest text."""

from decimal import Decimal
from typing import TYPE_CHECKING, Final

from compute_ops.core.offer_changed import OfferChangedError
from compute_ops.core.state.terms import Applicability
from compute_ops.providers.vast.offer_lookup import look_up_offer
from compute_ops.providers.vast.offer_validation import (
    OfferGoneError,
    OfferUnsuitableError,
    check_offer,
)
from compute_ops.providers.vast.rent_terms import check_terms

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Bandwidth, InstanceTerms
    from compute_ops.providers.vast.offers import Offer
    from compute_ops.providers.vast.rent_request import RentalRequest
    from compute_ops.providers.vast.rent_terms import RentalTerms
    from compute_ops.providers.vast.vast_client import VastClient

LIVE_UNIT: Final = "GB"


def exact(value: float | None) -> Decimal | None:
    """Return a published live number as the decimal it is written as."""
    return None if value is None else Decimal(repr(value))


def shown(rate: Decimal | None) -> str:
    """Return a rate as exact text, or say that none applies."""
    return "not applicable" if rate is None else f"{rate:f}"


def accepted_rate(side: Bandwidth) -> Decimal | None:
    """Return the rate accepted for one direction, None when it has none."""
    return side.rate if side.mode is Applicability.PUBLISHED else None


def check_live_offer(
    offer: Offer, accepted: InstanceTerms, kept: str | None = None
) -> None:
    """Refuse an offer whose rate, bandwidth, unit or room differs from accepted."""
    sides = (
        ("inbound", accepted.inbound, offer.inet_down_cost),
        ("outbound", accepted.outbound, offer.inet_up_cost),
    )
    pairs: list[tuple[str, Decimal | None, Decimal | None]] = [
        ("hourly rate", accepted.hourly_rate, exact(offer.price_per_hour))
    ]
    for name, side, live in sides:
        if side.unit not in (None, LIVE_UNIT):
            what = f"{name} bandwidth unit"
            raise OfferChangedError(offer.offer_id, what, side.unit, LIVE_UNIT, kept)
        pairs.append((f"{name} bandwidth", accepted_rate(side), exact(live)))
    for what, agreed, now in pairs:
        if agreed != now:
            raise OfferChangedError(
                offer.offer_id, what, shown(agreed), shown(now), kept
            )
    if offer.disk_space_gb < accepted.disk_gb:
        have, want = f"{offer.disk_space_gb:.0f}GB", f"{accepted.disk_gb}GB"
        raise OfferChangedError(offer.offer_id, "disk allocation", want, have, kept)


def recheck_offer(
    client: VastClient,
    request: RentalRequest,
    terms: RentalTerms,
    kept: str | None,
) -> None:
    """Look the offer up again and refuse it unless it is still as accepted."""
    try:
        live = look_up_offer(client, request.offer_id, request.requirement.disk_gb)
        check_offer(live, request.requirement)
    except OfferGoneError as gone:
        if kept is None:
            raise
        raise OfferChangedError(
            request.offer_id, "availability", "listed", "gone", kept
        ) from gone
    except OfferUnsuitableError as unfit:
        if kept is None:
            raise
        raise OfferChangedError(
            request.offer_id, "suitability", "suitable", unfit.reason, kept
        ) from unfit
    accepted = check_terms(terms, live, request.requirement)
    check_live_offer(live, accepted, kept)
