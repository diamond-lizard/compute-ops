#!/usr/bin/env python3
# Describe measured provider usage over an exact interval; imported, not run.
"""Usage is an observed amount, never a price, estimate or accepted term."""

from dataclasses import dataclass
from datetime import UTC
from typing import TYPE_CHECKING

from compute_ops.providers.base.identity import nonempty_text

if TYPE_CHECKING:
    from datetime import datetime
    from decimal import Decimal


def _instant(value: datetime, field: str) -> datetime:
    """Return the UTC instant, so a repeated local hour still orders correctly."""
    if value.utcoffset() is None:
        message = f"Expected a timezone-aware usage {field}"
        raise ValueError(message)
    return value.astimezone(UTC)


@dataclass(frozen=True, slots=True, kw_only=True)
class Usage:
    """Measured amount in the stated unit over the half-open interval."""

    amount: Decimal
    unit: str
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        """Admit a genuine zero; reject non-finite, unitless or empty-span usage."""
        if not self.amount.is_finite() or self.amount < 0:
            message = "Expected a finite nonnegative usage amount"
            raise ValueError(message)
        nonempty_text(self.unit, "usage unit")
        if _instant(self.end, "end") <= _instant(self.start, "start"):
            message = "Expected a positive usage interval"
            raise ValueError(message)


@dataclass(frozen=True, slots=True, kw_only=True)
class TransferUsage:
    """Measured transfer per direction; None means no measurement, not zero."""

    inbound: Usage | None = None
    outbound: Usage | None = None
