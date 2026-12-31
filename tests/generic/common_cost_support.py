#!/usr/bin/env python3
# Build cost-bearing report rows: accepted terms, current rates and measured usage.
"""Each helper sets one fact of a recorded row and leaves the others unknown."""

from datetime import timedelta
from decimal import Decimal

from common_render_facts import NOW

from compute_ops.core.state.terms import (
    Applicability,
    Bandwidth,
    InstanceTerms,
    Quote,
    VolumeTerms,
)
from compute_ops.providers.base.provider_rates import PublishedRate
from compute_ops.providers.base.provider_usage import Usage


def rate(amount: str, unit: str, currency: str = "USD") -> PublishedRate:
    """Build a published current rate."""
    return PublishedRate(amount=Decimal(amount), currency=currency, unit=unit)


def usage(amount: str, unit: str = "GB", *, hours: int = 2) -> Usage:
    """Build measured usage ending at the report time."""
    return Usage(
        amount=Decimal(amount), unit=unit, start=NOW - timedelta(hours=hours), end=NOW
    )


def _side(price: str | None, unit: str) -> Bandwidth:
    if price is None:
        return Bandwidth(Applicability.NOT_APPLICABLE)
    return Bandwidth(Applicability.PUBLISHED, Decimal(price), unit)


def transfer_quote(
    inbound: str | None, outbound: str | None, unit: str = "GB"
) -> Quote:
    """Build accepted instance terms; None marks a direction as not applicable."""
    terms = InstanceTerms(
        10, Decimal("0.5"), _side(inbound, unit), _side(outbound, unit)
    )
    return Quote("offer", "USD", terms)


def storage_quote(monthly: str, currency: str = "USD") -> Quote:
    """Build accepted volume terms whose requested size is deliberately 10 GiB."""
    terms = VolumeTerms(10, Decimal(monthly), Decimal("0.001"), 20)
    return Quote("cap", currency, terms)
