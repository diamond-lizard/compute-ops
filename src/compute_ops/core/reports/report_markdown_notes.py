#!/usr/bin/env python3
# Render billing coverage and the reach commands that are safe to paste.
"""A reach command appears only when pinned; a recording hint only when verified."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.markdown_table import markdown_table
from compute_ops.core.reports.report_markdown_charges import span
from compute_ops.core.reports.report_text import code, safe_row

if TYPE_CHECKING:
    from compute_ops.core.reports.report_billing_types import BillingCoverage
    from compute_ops.core.reports.report_types import Report


def _scope(item: BillingCoverage) -> str | None:
    if item.ref is None:
        return None
    kind = "-" if item.kind is None else item.kind.value
    return f"{kind} {qualified(item.ref)}"


def billing_section(report: Report) -> str:
    """Show each provider's billing state and eligible count, gaps included."""
    items = report.billing_coverage
    if not items:
        return ""
    causes = any(c.cause is not None for c in items)
    extra = ("Cause",) if causes else ()
    heads = ("Provider", "Scope", "State", "Eligible", "Covered", *extra)
    rows = [
        safe_row(
            c.provider,
            _scope(c),
            c.state,
            c.eligible,
            None if c.covered is None else span(c.covered),
            *((c.cause,) if causes else ()),
        )
        for c in items
    ]
    return "## Billing coverage\n\n" + markdown_table(heads, rows)


def reach_section(report: Report) -> str:
    """List pinned ssh commands and the verified step for an unrecorded host key."""
    lines = []
    for row in report.resources:
        link = row.connection
        if link is None:
            continue
        if link.reach is not None:
            lines.append(f"- {qualified(row.ref)}: {code(link.reach)}")
        elif link.record_command is not None:
            hint = f"host key not recorded; record it with {code(link.record_command)}"
            lines.append(f"- {qualified(row.ref)}: {hint}")
    return "## Reach\n\n" + "\n".join(lines) if lines else ""
