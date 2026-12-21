#!/usr/bin/env python3
# Build charge-bearing reports and render both formats for output tests.
"""Rows start recorded; a test names the charges, coverage and window it needs."""

import json
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from common_render_facts import NOW
from common_render_support import Parts, render, report

from compute_ops.core.reports.report_billing_types import (
    BillingCoverage,
    BillingState,
)
from compute_ops.core.reports.report_charge_types import (
    ChargeSource,
    ReportCharges,
    ReportedCharge,
)
from compute_ops.providers.base.provider_ledger import Charge, ChargeWindow

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import Report, ReportRow

WINDOW = ChargeWindow(start=NOW - timedelta(days=7), end=NOW)


def charge(
    row: ReportRow,
    amount: str,
    *,
    source: ChargeSource = ChargeSource.LEDGER,
    record_id: str | None = None,
) -> ReportedCharge:
    """Build one attributed charge covering exactly the requested window."""
    found = Charge(
        ref=row.ref,
        kind=row.kind,
        category="compute",
        amount=Decimal(amount),
        currency="USD",
        start=WINDOW.start,
        end=WINDOW.end,
        provider_record_id=record_id,
    )
    return ReportedCharge(charge=found, source=source)


def charged(
    row: ReportRow,
    *records: ReportedCharge,
    partial: bool = False,
    coverage: ChargeWindow | None = WINDOW,
) -> ReportRow:
    """Attach the given records and their provable coverage to a row."""
    found = ReportCharges(records=records, coverage=coverage, partial=partial)
    return replace(row, charges=found)


def scope(row: ReportRow, state: BillingState) -> BillingCoverage:
    """Build the scoped retrieval state for one row."""
    return BillingCoverage(
        provider=row.ref.provider,
        state=state,
        eligible=1,
        kind=row.kind,
        ref=row.ref,
        covered=WINDOW,
    )


def charge_report(
    *rows: ReportRow,
    billing: tuple[BillingCoverage, ...] = (),
    window: ChargeWindow | None = WINDOW,
) -> Report:
    """Assemble a report carrying the requested charge window."""
    found = report(Parts(resources=rows, billing=billing))
    return replace(found, charge_window=window)


def both(found: Report) -> tuple[dict[str, Any], str]:
    """Return the decoded JSON document and the markdown for one report."""
    document = json.loads(render(found).text)
    return document, render(found, as_json=False).text
