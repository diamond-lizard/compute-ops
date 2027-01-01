#!/usr/bin/env python3
# Imported by the rental summary: what is shown before an existing volume is attached.
"""Listed facts come from the live row; rates only from the purchase on record."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.damaged_price import DAMAGED_PRICE
from compute_ops.core.state.terms import VolumeTerms

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.rental_selection_types import VolumeChoice

NOT_PUBLISHED: Final = "not published"
BILLS: Final = (
    "This volume already bills for storage; the prices here don't include it."
)


def _rate(amount: Decimal | None, unit: str) -> str:
    return DAMAGED_PRICE if amount is None else f"{amount:f} {unit}"


def existing_lines(choice: VolumeChoice) -> list[str]:
    """Describe the volume already owned; nothing is shown for new capacity."""
    info, bought = choice.info, choice.bought
    if choice.offer is not None or info is None:
        return []
    provider, size = info.ref.provider, info.size_gb
    shown = NOT_PUBLISHED if size is None else f"{size} GiB"
    lines = [f"Listed by {provider.capitalize()} now: size {shown}", BILLS]
    if bought is not None and isinstance(terms := bought.terms, VolumeTerms):
        monthly = _rate(terms.price_per_gb_month, f"{bought.currency}/GB-month")
        hourly = _rate(terms.quoted_hourly, f"{bought.currency}/hour")
        lines.append(f"Rate accepted when you bought it: {monthly}; {hourly}")
    status = line_safe(info.state) if info.state else NOT_PUBLISHED
    return [*lines, f"{provider}.status: {status}"]
