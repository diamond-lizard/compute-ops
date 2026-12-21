#!/usr/bin/env python3
# Build neutral charges, ledgers and evidence for report tests.
"""Neutral builders for report charge evidence tests."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_charge_evidence import charge_evidence
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_ledger import (
    Charge,
    ChargeLedger,
    ChargeWindow,
    LedgerCoverage,
)

if TYPE_CHECKING:
    from compute_ops.core.reports.report_charge_types import ReportCharges

REF = ResourceId("vast", "19")
OPENS = datetime(2026, 1, 2, tzinfo=UTC)
WINDOW = ChargeWindow(start=OPENS, end=OPENS + timedelta(days=1))


def hour(count: int) -> datetime:
    """Return a stamp this many hours after the window opens."""
    return OPENS + timedelta(hours=count)


def charge(  # noqa: PLR0913
    *,
    amount: Decimal = Decimal(5),
    start: datetime = OPENS,
    end: datetime | None = None,
    record_id: str | None = "a",
    category: str = "contract",
    currency: str = "USD",
    ref: ResourceId = REF,
    kind: ResourceKind = ResourceKind.VOLUME,
) -> Charge:
    """Build one charge; a missing end makes it a point posting."""
    return Charge(
        ref=ref,
        kind=kind,
        category=category,
        amount=amount,
        currency=currency,
        start=start,
        end=start if end is None else end,
        provider_record_id=record_id,
    )


def ledger(
    *charges: Charge,
    coverage: LedgerCoverage = LedgerCoverage.AVAILABLE,
    covered: ChargeWindow | None = None,
) -> ChargeLedger:
    """Build a ledger with its explicit retrieval state."""
    return ChargeLedger(charges=charges, coverage=coverage, covered=covered)


def evidence(
    *,
    incidental: tuple[Charge, ...] = (),
    found: ChargeLedger | None = None,
    window: ChargeWindow | None = WINDOW,
) -> ReportCharges | None:
    """Reduce evidence for the volume used throughout these tests."""
    return charge_evidence(REF, ResourceKind.VOLUME, incidental, found, window)
