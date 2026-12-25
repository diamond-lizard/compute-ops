#!/usr/bin/env python3
# Read one resource's ledger and state what that proved.
"""A classified failure is a failed lookup; no provider text is carried."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.reports.report_billing_types import BillingCoverage, BillingState
from compute_ops.core.reports.report_charge_evidence import charge_evidence
from compute_ops.providers.base.provider_ledger import ChargeLedger, LedgerCoverage
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.reports.inventory_types import ChargeReader
    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.providers.base.provider_failures import FailureCause
    from compute_ops.providers.base.provider_ledger import ChargeWindow

_STATES: Final = {
    LedgerCoverage.AVAILABLE: BillingState.AVAILABLE,
    LedgerCoverage.PARTIAL: BillingState.PARTIAL,
    LedgerCoverage.UNAVAILABLE: BillingState.UNAVAILABLE,
    LedgerCoverage.FAILED: BillingState.FAILED,
}


def shown(
    row: ReportRow, ledger: ChargeLedger | None, window: ChargeWindow | None
) -> ReportRow:
    """Attach what the listing and any ledger answer reported; else keep the row."""
    seen = row.observation.incidental_charges
    held = charge_evidence(row.ref, row.kind, seen, ledger, window)
    return row if held is None else replace(row, charges=held)


def _read(
    read: ChargeReader, row: ReportRow, window: ChargeWindow
) -> tuple[ChargeLedger, FailureCause | None]:
    try:
        return read(row.ref, row.kind, window), None
    except ProviderCallError as error:
        failed = ChargeLedger(charges=(), coverage=LedgerCoverage.FAILED)
        return failed, error.failure.cause


def resource(
    row: ReportRow, read: ChargeReader, window: ChargeWindow
) -> tuple[ReportRow, BillingCoverage]:
    """Read one resource's ledger; the entry never claims more than was proved."""
    ledger, cause = _read(read, row, window)
    out = shown(row, ledger, window)
    held = out.charges
    state = _STATES[ledger.coverage]
    if state is BillingState.AVAILABLE and (held is None or held.partial):
        state = BillingState.PARTIAL
    covered = None if held is None else held.coverage
    entry = BillingCoverage(
        row.ref.provider,
        state,
        1,
        kind=row.kind,
        ref=row.ref,
        covered=covered,
        cause=cause,
        none_listed=ledger.none_listed,
    )
    return out, entry
