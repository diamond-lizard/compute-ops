#!/usr/bin/env python3
# Define the typed cost facts that both report formats render without recomputing.
"""Each amount names its category, basis, currency, unit and period or horizon."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from datetime import datetime
    from decimal import Decimal

    from compute_ops.providers.base.provider_usage import Usage

HOUR: Final = "hour"
TRANSFER_UNITS: Final = frozenset({"GB"})
STORAGE_UNIT: Final = "GB/month"
MONTH: Final = "month"


class Category(StrEnum):
    """Cost categories that stay apart: compute, each transfer direction, storage."""

    COMPUTE = "compute"
    INBOUND = "inbound"
    OUTBOUND = "outbound"
    STORAGE = "storage"


class Basis(StrEnum):
    """Which rate an amount was computed from; accepted and current never mix."""

    ACCEPTED_HOURLY = "accepted_hourly_rate"
    ACCEPTED_TRANSFER = "accepted_transfer_rate"
    ACCEPTED_STORAGE = "accepted_price_per_gb_month"
    CURRENT_STORAGE = "current_price_per_gb_month"


SCOPES: Final = {
    Category.COMPUTE: "instance with its disk; transfer and volumes excluded",
    Category.INBOUND: "instance inbound transfer only",
    Category.OUTBOUND: "instance outbound transfer only",
    Category.STORAGE: "volume storage only",
}


@dataclass(frozen=True, slots=True, kw_only=True)
class Estimate:
    """Historical spend at an accepted rate over a stated period."""

    category: Category
    basis: Basis
    currency: str
    rate: Decimal
    rate_unit: str
    amount: Decimal
    start: datetime
    end: datetime
    usage: Usage | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Projection:
    """One month of storage for a verified size at an accepted or current rate."""

    basis: Basis
    currency: str
    rate: Decimal
    rate_unit: str
    size_gb: int
    amount: Decimal
    horizon: str = MONTH
