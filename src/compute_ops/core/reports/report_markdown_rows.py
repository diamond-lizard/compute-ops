#!/usr/bin/env python3
# Render live resources as markdown tables with provider extras as generic columns.
"""Foreign groups show a count; their rows appear only when the report carries them."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.markdown_table import markdown_table
from compute_ops.core.reports.report_estimates import (
    compute_estimate,
    storage_projection,
)
from compute_ops.core.reports.report_text import line_safe, plain, safe_row
from compute_ops.core.state.terms import VolumeTerms
from compute_ops.providers.base.provider_inventory import VolumeInfo

if TYPE_CHECKING:
    from datetime import datetime

    from compute_ops.core.reports.report_types import Report, ReportRow

HEADERS = ("Kind", "ID", "Label", "Recorded", "State", "Size GB", "Accepted")
TAIL = ("Est. so far", "Monthly (accepted)")


def _extras(row: ReportRow) -> dict[str, object]:
    return {
        f"{name}.{key}": value
        for name, body in row.observation.extras.items()
        for key, value in body.items()
    }


def _accepted(row: ReportRow) -> str | None:
    quote = row.terms
    if quote is None:
        return None
    if isinstance(quote.terms, VolumeTerms):
        return f"{quote.terms.price_per_gb_month}/GB-month {quote.currency}"
    return f"{quote.terms.hourly_rate}/hour {quote.currency}"


def _amount(found: dict[str, object] | None) -> object:
    return None if found is None else f"{found['amount']} {found['currency']}"


def _size(row: ReportRow) -> int | None:
    info = row.observation
    return info.size_gb if isinstance(info, VolumeInfo) else None


def _state(row: ReportRow) -> object:
    info = row.observation
    return info.state if isinstance(info, VolumeInfo) else info.state.value


def _table(rows: tuple[ReportRow, ...], now: datetime) -> str:
    names = sorted({name for row in rows for name in _extras(row)})
    body = [
        safe_row(
            row.kind.value,
            qualified(row.ref),
            row.label,
            "yes" if row.recorded else "no",
            _state(row),
            _size(row),
            _accepted(row),
            _amount(compute_estimate(row, now)),
            _amount(storage_projection(row)),
            *(plain(_extras(row).get(name)) for name in names),
        )
        for row in rows
    ]
    heads = (*HEADERS, *TAIL, *(line_safe(n).replace("|", "\\|") for n in names))
    return markdown_table(heads, body)


def resources_section(report: Report, now: datetime) -> str:
    """Show tool-labelled rows, or an explicit note that none were seen."""
    if report.resources:
        return "## Resources\n\n" + _table(report.resources, now)
    note = "No tool-labelled resources were listed."
    if report.provider_errors:
        note += " Inventory is incomplete, so this does not show absence."
    return f"## Resources\n\n{note}"


def other_section(report: Report, now: datetime) -> str:
    """Count other resources per provider and expand rows only when supplied."""
    lines = [
        f"- {line_safe(g.provider)}: {g.count} other"
        + (" (partial count)" if g.partial else "")
        for g in report.other_resources
    ]
    shown = tuple(row for g in report.other_resources for row in g.rows)
    if shown:
        lines += ["", _table(shown, now)]
    return "## Other resources\n\n" + "\n".join(lines) if lines else ""
