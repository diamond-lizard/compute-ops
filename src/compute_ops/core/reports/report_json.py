#!/usr/bin/env python3
# Build the one JSON object that both reports return.
"""Every section is always present; a partial result never looks like an empty one."""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_costs import row_costs, storage_totals
from compute_ops.core.reports.report_json_charges import window_object
from compute_ops.core.reports.report_json_costs import total_object
from compute_ops.core.reports.report_json_parts import (
    coverage_object,
    issue_object,
    operation_object,
    problem_object,
)
from compute_ops.core.reports.report_json_rows import row_object
from compute_ops.core.reports.report_recovery_output import recovery_object
from compute_ops.core.reports.report_resolution_rows import resolution_objects

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import Report
    from compute_ops.core.tool_identity import ToolIdentity


def _default(item: object) -> str:
    return item.isoformat() if isinstance(item, datetime) else str(item)


def render_json(report: Report, now: datetime, tool: ToolIdentity) -> str:
    """Return the report as one JSON object followed by a newline."""
    costs = tuple(row_costs(row, now) for row in report.resources)
    document = {
        "report_time": now.astimezone(UTC).isoformat(),
        "recovery": recovery_object(report),
        "recovery_resolutions": resolution_objects(report),
        "charge_window": window_object(report.charge_window),
        "resources": [
            row_object(row, found)
            for row, found in zip(report.resources, costs, strict=True)
        ],
        "other_resources": [
            {
                "provider": group.provider,
                "count": group.count,
                "partial": group.partial,
                "rows": [row_object(row, None) for row in group.rows],
            }
            for group in report.other_resources
        ],
        "cost_totals": [total_object(t) for t in storage_totals(costs)],
        "operations": [operation_object(op) for op in report.operations],
        "issues": [issue_object(issue, tool) for issue in report.issues],
        "provider_errors": [problem_object(p) for p in report.provider_errors],
        "billing_coverage": [coverage_object(c) for c in report.billing_coverage],
    }
    return json.dumps(document, indent=2, default=_default) + "\n"
