#!/usr/bin/env python3
# Say where a listed label differs from the one recorded for the same resource.
"""A record is matched by ID, so its label may since have been altered or removed."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_text import line_safe
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import Report, ReportRow


def recorded_label(row: ReportRow) -> str | None:
    """Return the label the local record holds, or None for an unrecorded row."""
    return None if row.resource is None else row.resource.target.label


def _note(row: ReportRow, held: str) -> str:
    now = f"with label {row.label}" if row.label else "without a label"
    text = f"{qualified(row.ref)}: recorded with label {held}, but now listed {now}"
    if row.kind is ResourceKind.INSTANCE and not row.owned:
        text += "; connection details are therefore withheld"
    return text


def label_notes_section(report: Report) -> str:
    """List each recorded resource whose listed label is altered or missing."""
    lines = [
        f"- {line_safe(_note(row, held))}"
        for row in report.resources
        if (held := recorded_label(row)) is not None and held != row.label
    ]
    return "## Changed labels\n\n" + "\n".join(lines) if lines else ""
