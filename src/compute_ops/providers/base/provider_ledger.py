"""Attributable provider charges and independent evidence of retrieval scope."""

from dataclasses import dataclass
from datetime import UTC
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import datetime
    from decimal import Decimal

    from compute_ops.providers.base.identity import ResourceId, ResourceKind


class LedgerCoverage(StrEnum):
    """Coverage of an explicitly requested charge lookup."""

    AVAILABLE = "available"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


class Placement(StrEnum):
    """Where a charge period falls relative to a half-open window."""

    INSIDE = "inside"
    OUTSIDE = "outside"
    STRADDLING = "straddling"


def to_utc(stamp: datetime) -> datetime:
    """Return the same instant in UTC, keeping repeated local hours distinct."""
    if stamp.utcoffset() is None:
        message = "charge timestamps must include a timezone"
        raise ValueError(message)
    return stamp.astimezone(UTC)


@dataclass(frozen=True, slots=True, kw_only=True)
class ChargeWindow:
    """Half-open UTC interval [start, end); a charge is never prorated into it."""

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        """Require aware, nonempty bounds and normalize them to UTC."""
        start, end = to_utc(self.start), to_utc(self.end)
        if start >= end:
            message = "charge window must be nonempty and ordered"
            raise ValueError(message)
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)

    def place(self, start: datetime, end: datetime) -> Placement:
        """Classify a point (start == end) or an ordered duration by instants."""
        start, end = to_utc(start), to_utc(end)
        if end < start:
            message = "charge period must not be reversed"
            raise ValueError(message)
        if start == end:
            inside = self.start <= start < self.end
            return Placement.INSIDE if inside else Placement.OUTSIDE
        if end <= self.start or start >= self.end:
            return Placement.OUTSIDE
        inside = self.start <= start and end <= self.end
        return Placement.INSIDE if inside else Placement.STRADDLING

    def intersect(self, other: ChargeWindow) -> ChargeWindow | None:
        """Return the shared interval, or None when nothing is shared."""
        start, end = max(self.start, other.start), min(self.end, other.end)
        return ChargeWindow(start=start, end=end) if start < end else None


@dataclass(frozen=True, slots=True, kw_only=True)
class Charge:
    """One attributable amount; keep currency, period, resource kind and source."""

    ref: ResourceId
    kind: ResourceKind
    category: str
    amount: Decimal
    currency: str
    start: datetime
    end: datetime
    provider_record_id: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ChargeLedger:
    """Entries and coverage; ``covered`` is verified, ``none_listed`` a whole read."""

    charges: tuple[Charge, ...]
    coverage: LedgerCoverage
    detail: str | None = None
    covered: ChargeWindow | None = None
    none_listed: bool = False
    counted: ChargeWindow | None = None  # amounts total this, which holds the request
