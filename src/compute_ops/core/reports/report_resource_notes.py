#!/usr/bin/env python3
# Explain each resource's provenance and explicit retention in words and JSON.
"""Retention is a historical disposition; it never says ready or replaces terms."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_rows import history_of
from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from compute_ops.core.reports.report_recovery_types import ResourceHistory
    from compute_ops.core.reports.report_types import Report, ReportRow

KEPT = (
    "retained by explicit decision; original provenance, accepted terms and "
    "readiness evidence are unchanged"
)


def _note(item: ResourceHistory) -> str:
    if not item.retained:
        return "recorded by manual adoption; accepted terms and history are unknown"
    parts = [KEPT]
    if item.restored:
        parts.append("it settled a matching historical attempt")
    if item.retained_at is not None:
        parts.append(f"retained at {item.retained_at}")
    if item.gaps:
        absent = ", ".join(item.gaps)
        parts.append(f"not ready, still absent: {absent}")
        parts.append("this gap is no longer pending work")
    return "; ".join(parts)


def history_object(row: ReportRow) -> dict[str, object] | None:
    """Return provenance and retention as JSON, or null without either."""
    item = history_of(row)
    if item is None:
        return None
    return {
        "provenance": item.provenance.value,
        "retained": item.retained,
        "restored_match": item.restored,
        "retained_at": item.retained_at,
        "attempt_id": item.attempt_id,
        "absent_evidence": list(item.gaps),
        "ready": False if item.gaps else None,
    }


def resource_notes_section(report: Report) -> str:
    """List manual and retained resources with their historical disposition."""
    lines = []
    for row in report.resources:
        item = history_of(row)
        if item is not None:
            lines.append(f"- {qualified(row.ref)}: {line_safe(_note(item))}")
    return "## Resource history\n\n" + "\n".join(lines) if lines else ""
