#!/usr/bin/env python3
# Render recorded recovery actions; only durable audit rows can label a resolution.
"""Forgetting, deleting and the rest appear only as the actions that were recorded."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.markdown_table import markdown_table
from compute_ops.core.reports.report_recovery_output import resolutions_of
from compute_ops.core.reports.report_text import safe_row

if TYPE_CHECKING:
    from compute_ops.core.reports.report_recovery_types import ResolutionRow
    from compute_ops.core.reports.report_types import Report

HEADS = ("Action", "Kind", "Resource", "Attempt", "Operation", "At")


def _row(item: ResolutionRow) -> tuple[str, ...]:
    ref = None if item.ref is None else qualified(item.ref)
    return safe_row(
        item.action, item.kind.value, ref, item.attempt_id, item.operation_id, item.at
    )


def resolution_section(report: Report) -> str:
    """List the recorded recovery resolutions, oldest first, or nothing."""
    items = resolutions_of(report)
    if not items:
        return ""
    return "## Recovery resolutions\n\n" + markdown_table(
        HEADS, [_row(i) for i in items]
    )


def resolution_objects(report: Report) -> list[dict[str, object]]:
    """Return every recorded resolution; the list is empty when there are none."""
    return [
        {
            "action": item.action,
            "provider": item.provider,
            "kind": item.kind.value,
            "id": None if item.ref is None else item.ref.native_id,
            "qualified_id": None if item.ref is None else qualified(item.ref),
            "attempt_id": item.attempt_id,
            "operation_id": item.operation_id,
            "at": item.at,
        }
        for item in resolutions_of(report)
    ]
