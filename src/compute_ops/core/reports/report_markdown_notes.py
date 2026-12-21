#!/usr/bin/env python3
# Render billing coverage and the reach commands that are safe to paste.
"""A reach command appears only when pinned; a recording hint only when verified."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.markdown_table import markdown_table
from compute_ops.core.reports.report_text import code, safe_row

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import Report

NO_LEDGER = "No actual charges are shown; estimates are separate from charges."


def billing_section(report: Report) -> str:
    """Show each provider's billing state and eligible count, gaps included."""
    rows = [safe_row(c.provider, c.state, c.eligible) for c in report.billing_coverage]
    if not rows:
        return ""
    table = markdown_table(("Provider", "State", "Eligible"), rows)
    return f"## Billing coverage\n\n{NO_LEDGER}\n\n{table}"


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
