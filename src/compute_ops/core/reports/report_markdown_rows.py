#!/usr/bin/env python3
# Render live resources as markdown tables with provider extras as generic columns.
"""Other groups show a count; their rows appear only when the report carries them."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.markdown_table import markdown_table
from compute_ops.core.reports.report_costs import eligible
from compute_ops.core.reports.report_markdown_costs import COST_HEADS, cost_cells
from compute_ops.core.reports.report_text import line_safe, plain, safe_row
from compute_ops.core.state.damaged_price import DAMAGED_PRICE
from compute_ops.core.state.terms import VolumeTerms
from compute_ops.providers.base.provider_inventory import InstanceState, VolumeInfo

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.reports.report_cost_rows import RowCosts
    from compute_ops.core.reports.report_types import Report, ReportRow

HEADERS = ("Kind", "ID", "Label", "Recorded", "State", "Size GiB", "Accepted")


def _extras(row: ReportRow) -> dict[str, object]:
    return {
        f"{name}.{key}": value
        for name, body in row.observation.extras.items()
        for key, value in body.items()
    }


def _accepted(row: ReportRow) -> str | None:
    if (quote := row.terms) is None or not eligible(row):
        return None
    if isinstance(quote.terms, VolumeTerms):
        rate = quote.terms.price_per_gb_month
        return DAMAGED_PRICE if rate is None else f"{rate}/GB-month {quote.currency}"
    hourly = quote.terms.hourly_rate
    return DAMAGED_PRICE if hourly is None else f"{hourly}/hour {quote.currency}"


def _size(row: ReportRow) -> int | None:
    info = row.observation
    return info.size_gb if isinstance(info, VolumeInfo) else None


def _state(row: ReportRow) -> object:
    info = row.observation
    if isinstance(info, VolumeInfo):
        return info.state
    word = info.raw_state
    foreign = info.state is InstanceState.UNKNOWN and word != info.state.value
    if foreign and word and not word.isspace():
        return f"{info.state.value} ({word})"
    return info.state.value


def _table(rows: tuple[ReportRow, ...], costs: Sequence[RowCosts | None]) -> str:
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
            *cost_cells(found),
            *(plain(_extras(row).get(name)) for name in names),
        )
        for row, found in zip(rows, costs, strict=True)
    ]
    heads = (*HEADERS, *COST_HEADS, *(line_safe(n).replace("|", "\\|") for n in names))
    return markdown_table(heads, body)


def resources_section(report: Report, costs: Sequence[RowCosts | None]) -> str:
    """Show tool-labelled and recorded rows, or a note that none were seen."""
    if report.resources:
        return "## Resources\n\n" + _table(report.resources, costs)
    note = "No tool-labelled or recorded resources were listed."
    if report.provider_errors:
        note += " Inventory is incomplete, so this does not show absence."
    return f"## Resources\n\n{note}"


def other_section(report: Report) -> str:
    """Count other resources per provider and expand rows only when supplied."""
    lines = [
        f"- {line_safe(g.provider)}: {g.count} other"
        + (" (partial count)" if g.partial else "")
        for g in report.other_resources
    ]
    shown = tuple(row for g in report.other_resources for row in g.rows)
    if shown:
        lines += ["", _table(shown, (None,) * len(shown))]
    return "## Other resources\n\n" + "\n".join(lines) if lines else ""
