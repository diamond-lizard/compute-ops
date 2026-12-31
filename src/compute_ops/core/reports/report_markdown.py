#!/usr/bin/env python3
# Compose the markdown report from its sections, most urgent first.
"""One composition serves both modes; only the title differs."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_costs import row_costs
from compute_ops.core.reports.report_labels import label_notes_section
from compute_ops.core.reports.report_markdown_attention import (
    attention_section,
    operations_section,
    problems_section,
)
from compute_ops.core.reports.report_markdown_charges import charges_section
from compute_ops.core.reports.report_markdown_cost_notes import cost_notes_section
from compute_ops.core.reports.report_markdown_key import key_section
from compute_ops.core.reports.report_markdown_notes import (
    billing_section,
    reach_section,
)
from compute_ops.core.reports.report_markdown_rows import (
    other_section,
    resources_section,
)
from compute_ops.core.reports.report_pin_origin import pin_section
from compute_ops.core.reports.report_recovery_output import recovery_section
from compute_ops.core.reports.report_resolution_rows import resolution_section
from compute_ops.core.reports.report_resource_notes import resource_notes_section
from compute_ops.core.reports.report_saved_pin import saved_section
from compute_ops.core.reports.report_size_notes import size_notes_section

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
        recovery_section(report),
        resolution_section(report),
        problems_section(report),
        key_section(report),
        attention_section(report, tool),
        operations_section(report),
        resources_section(report, costs),
        label_notes_section(report),
        size_notes_section(report),
        resource_notes_section(report),
        other_section(report),
        charges_section(report),
        cost_notes_section(report, costs),
        billing_section(report),
        pin_section(report),
        reach_section(report),
        saved_section(report),
    )
    return "\n\n".join(s for s in sections if s) + "\n"
