"""Keep exact wire prices separate from approximate display and usage numbers."""

from decimal import Decimal
from math import isfinite


def exact(value: object) -> Decimal | None:
    """Read a finite JSON number without coercing strings or booleans."""
    if isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        decimal = value
    elif isinstance(value, int):
        decimal = Decimal(value)
    elif isinstance(value, float):
        decimal = Decimal(str(value))
    else:
        return None
    return decimal if decimal.is_finite() else None


def approximate(value: object) -> float | None:
    """Read a non-price observation as float only when it remains finite."""
    if isinstance(value, bool) or not isinstance(value, int | float | Decimal):
        return None
    try:
        result = float(value)
    except OverflowError:
        return None
    return result if isfinite(result) else None
