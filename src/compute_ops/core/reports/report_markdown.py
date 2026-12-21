#!/usr/bin/env python3
# Compose the markdown report from its sections, most urgent first.
"""One composition serves both modes; only the title differs."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_costs import row_costs
from compute_ops.core.reports.report_markdown_attention import (
    attention_section,
    operations_section,
    problems_section,
)
from compute_ops.core.reports.report_markdown_charges import charges_section
from compute_ops.core.reports.report_markdown_cost_notes import cost_notes_section
from compute_ops.core.reports.report_markdown_notes import (
    billing_section,
    reach_section,
)
from compute_ops.core.reports.report_markdown_rows import (
    other_section,
    resources_section,
)

if TYPE_CHECKING:
    from datetime import datetime

    from compute_ops.core.reports.report_types import Report
    from compute_ops.core.tool_identity import ToolIdentity


def render_markdown(
    report: Report, title: str, now: datetime, tool: ToolIdentity
) -> str:
    """Return the report as markdown, omitting sections with nothing to say."""
    costs = tuple(row_costs(row, now) for row in report.resources)
    sections = (
        f"# {title}\n\nReport time: {now.isoformat()}",
        problems_section(report),
        attention_section(report, tool),
        operations_section(report),
        resources_section(report, costs),
        other_section(report),
        charges_section(report),
        cost_notes_section(report, costs),
        billing_section(report),
        reach_section(report),
    )
    return "\n\n".join(s for s in sections if s) + "\n"
