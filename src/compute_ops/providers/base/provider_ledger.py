"""Attributable provider charges and independent evidence of retrieval scope."""

from dataclasses import dataclass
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
    """Observed entries and their coverage, including confirmed empty results."""

    charges: tuple[Charge, ...]
    coverage: LedgerCoverage
    detail: str | None = None
