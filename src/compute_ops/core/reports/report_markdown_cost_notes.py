#!/usr/bin/env python3
# Explain every shown estimate, projection and total with its basis and period.
"""Estimates are not charges; each line names its rate, unit and period."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_costs import storage_totals
from compute_ops.core.reports.report_markdown_costs import priced
from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.reports.report_cost_rows import CostTotal, RowCosts
    from compute_ops.core.reports.report_cost_types import Estimate, Projection
    from compute_ops.core.reports.report_types import Report

INTRO = "Estimates use accepted terms; projections are future spend. None are charges."


def _estimate(name: str, found: Estimate) -> str:
    usage = found.usage
    if usage is None:
        what = ""
    else:
        rate = priced(found.rate, found.rate_unit, found.currency)
        what = f" for {usage.amount} {usage.unit} at {rate}"
    return (
        f"- {name} {found.category.value} estimate: {found.amount} "
        f"{found.currency}{what}, {found.start.isoformat()} to {found.end.isoformat()}"
    )


def _projection(name: str, found: Projection) -> str:
    return (
        f"- {name} storage projection ({found.basis.value}): {found.amount} "
        f"{found.currency} per {found.horizon} for {found.size_gb} GiB"
    )


def _row_lines(name: str, costs: RowCosts) -> list[str]:
    lines = [
        _estimate(name, found)
        for found in (costs.compute, costs.inbound, costs.outbound)
        if found is not None
    ]
    shown = (costs.accepted_storage, costs.current_storage)
    return lines + [_projection(name, f) for f in shown if f is not None]


def _total(total: CostTotal) -> str:
    text = (
        f"- Total storage projection ({total.basis.value}): {total.amount} "
        f"{total.currency} per {total.horizon} over {total.included} volume(s)"
    )
    if total.partial:
        text += f"; partial, {total.missing} volume(s) without a comparable projection"
    return text


def cost_notes_section(report: Report, costs: Sequence[RowCosts | None]) -> str:
    """List each estimate and projection and the comparable monthly totals."""
    lines: list[str] = []
    for row, found in zip(report.resources, costs, strict=True):
        if found is not None:
            lines += _row_lines(qualified(row.ref), found)
    lines += [_total(t) for t in storage_totals(costs)]
    if not lines:
        return ""
    return "## Cost basis\n\n" + INTRO + "\n\n" + "\n".join(map(line_safe, lines))
