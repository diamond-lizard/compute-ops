#!/usr/bin/env python3
# Render attributed charges per resource, with their provenance and limits.
"""Charges are provider records; an absent amount is never shown as zero."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_billing_types import BillingState
from compute_ops.core.reports.report_text import code, line_safe

if TYPE_CHECKING:
    from compute_ops.core.reports.report_billing_types import BillingCoverage
    from compute_ops.core.reports.report_charge_types import ReportedCharge
    from compute_ops.core.reports.report_types import Report, ReportRow
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_ledger import Charge, ChargeWindow

INTRO = "Charges are provider billing records; estimates are listed separately."
UNSHOWN = "Destroyed resources are not included; check the provider's billing page."
UNKNOWN = "No amounts were retrieved; coverage is incomplete. This is not zero."

type Scopes = dict[tuple[ResourceKind | None, ResourceId], BillingCoverage]


def span(window: ChargeWindow) -> str:
    """Return a window as its two UTC instants."""
    return f"{window.start.isoformat()} to {window.end.isoformat()}"


def _money(charge: Charge) -> str:
    if charge.currency != "USD":
        return f"{charge.amount} {charge.currency}"
    sign = "-" if charge.amount.is_signed() else ""
    return f"{sign}${charge.amount.copy_abs()}"


def _record(item: ReportedCharge, window: ChargeWindow | None) -> str:
    charge = item.charge
    text = f"- {item.source.value} {charge.category}: {_money(charge)}"
    if window is None or (charge.start, charge.end) != (window.start, window.end):
        text += f", {charge.start.isoformat()} to {charge.end.isoformat()}"
    if charge.provider_record_id is not None:
        text += f" (record {code(charge.provider_record_id)})"
    return text


def _empty(state: BillingCoverage | None, *, partial: bool) -> str | None:
    if state is None:
        return UNKNOWN if partial else None
    if state.state is BillingState.AVAILABLE and not partial:
        return "No charges were recorded in the covered interval."
    if state.none_listed:
        return (
            f"None shown yet by the provider (state {state.state.value}); "
            "this is not zero."
        )
    return f"No amounts were retrieved (state {state.state.value}); this is not zero."


def _block(row: ReportRow, scopes: Scopes) -> str:
    found = row.charges
    if found is None:
        return ""
    state = scopes.get((row.kind, row.ref))
    note = _empty(state, partial=found.partial) if not found.records else None
    if not found.records and note is None:
        return ""
    lines = [f"### {row.kind.value} {code(qualified(row.ref))}"]
    covered = found.coverage
    if covered is None and state is not None:
        covered = state.covered
    if covered is None:
        lines.append("Covered interval: not established.")
    else:
        lines.append(f"Covered interval: {span(covered)} (UTC, end excluded).")
    if found.partial:
        lines.append("Amounts may be incomplete.")
    lines += [note] if note else [_record(item, covered) for item in found.records]
    return "\n".join(map(line_safe, lines))


def charges_section(report: Report) -> str:
    """List each eligible resource's charges, or the requested window alone."""
    window = report.charge_window
    scopes = {(c.kind, c.ref): c for c in report.billing_coverage if c.ref is not None}
    shown = [b for row in report.resources if (b := _block(row, scopes))]
    if not shown and window is None:
        return ""
    head = ["## Charges", INTRO, UNSHOWN]
    if window is not None:
        head.append(f"Requested window: {span(window)} (UTC, end excluded).")
    return "\n\n".join((*head, *shown))
