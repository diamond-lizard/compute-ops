#!/usr/bin/env python3
# Project the accepted rates of an unresolved create; never a computed total.
"""Only published, durable terms appear; unknown amounts stay unknown."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.terms import Applicability, InstanceTerms

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.recovery.preflight_types import CreateExposure
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.terms import Quote


@dataclass(frozen=True, slots=True, kw_only=True)
class Charge:
    """One accepted rate of one attempt, in its original currency and unit."""

    label: str
    item: str
    amount: Decimal | None  # None: the saved price is damaged
    currency: str
    unit: str


def _charge(
    label: str, quote: Quote, item: str, amount: Decimal | None, unit: str
) -> Charge:
    """Pair one accepted amount with the exact label and the quote's currency."""
    return Charge(
        label=label, item=item, amount=amount, currency=quote.currency, unit=unit
    )


def quote_charges(label: str, quote: Quote) -> tuple[Charge, ...]:
    """List every accepted rate of a quote, including both traffic directions."""
    terms = quote.terms
    if not isinstance(terms, InstanceTerms):
        # A preflight counts a damaged rate as a gap; a resumed recovery shows it.
        return (
            _charge(label, quote, "storage", terms.price_per_gb_month, "GB-month"),
            _charge(label, quote, "storage", terms.quoted_hourly, "hour"),
        )
    found = [_charge(label, quote, "compute", terms.hourly_rate, "hour")]
    for item, band in (("inbound", terms.inbound), ("outbound", terms.outbound)):
        if band.mode is Applicability.PUBLISHED and band.rate is not None:
            found.append(_charge(label, quote, item, band.rate, band.unit or ""))
    return tuple(found)


def attempt_charges(attempt: Attempt) -> tuple[Charge, ...]:
    """List an attempt's accepted rates under its exact discovery label."""
    return quote_charges(attempt.label, attempt.quote)


def possible_charges(create: CreateExposure) -> tuple[Charge, ...]:
    """Add a fresh volume's own attempt to the create's rates, in that order."""
    link = create.volume
    fresh = () if link is None or link.fresh is None else attempt_charges(link.fresh)
    return attempt_charges(create.attempt) + fresh
