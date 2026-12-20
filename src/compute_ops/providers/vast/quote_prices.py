#!/usr/bin/env python3
# Decode Vast rates and compare a volume quote at the requested allocation.
"""Keep exact wire prices separate from display and accepted terms."""

from decimal import MAX_EMAX, MIN_EMIN, Decimal, DecimalException, localcontext
from typing import TYPE_CHECKING, Final

from compute_ops.providers.base.provider_rates import PublishedRate
from compute_ops.providers.vast.wire_numbers import exact

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record

HOURS_PER_MONTH: Final = Decimal(720)
LOWER_FACTOR: Final = Decimal("0.99999")
UPPER_FACTOR: Final = Decimal("1.00001")


def published_rate(record: Record, field: str, unit: str) -> PublishedRate | None:
    """Return a nonnegative published USD rate, without coercing strings or null."""
    amount = exact(record.get(field))
    if amount is None or amount < 0:
        return None
    return PublishedRate(amount=amount, currency="USD", unit=unit)


def volume_prices_agree(monthly: Decimal, hourly: Decimal, size_gb: int) -> bool:
    """Check the inclusive relative bounds without rounding unequal prices together."""
    if monthly == 0 or hourly == 0:
        return monthly == hourly
    # Each bound is a product; precision need not span the gap between exponents.
    precision = max(
        len(monthly.as_tuple().digits) + Decimal(size_gb).adjusted() + 7,
        len(hourly.as_tuple().digits) + 3,
    )
    try:
        with localcontext(prec=precision, Emax=MAX_EMAX, Emin=MIN_EMIN):
            expected = monthly * size_gb
            quoted = HOURS_PER_MONTH * hourly
            return LOWER_FACTOR * expected <= quoted <= UPPER_FACTOR * expected
    except DecimalException:
        return False
