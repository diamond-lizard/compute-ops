"""What the operator reads from a reconciliation.

The markdown is rendered from the very dictionary that structured output
carries, so the human view and the machine view can never disagree about
what was found. Categories usually empty stay single lines; only those
holding something become tables.
"""

from typing import TYPE_CHECKING

from compute_ops.core.markdown_table import markdown_table
from compute_ops.core.reconcile_summary import summary_line
from compute_ops.core.reconcile_work_types import describe_key, operation_entry
from compute_ops.providers.vast.cost_report import entry_of, live_costings
from compute_ops.providers.vast.reconcile_tables import (
    LIVE_HEADERS,
    UNATTRIBUTABLE_HEADING,
    VANISHED_HEADING,
    category,
    listed,
    live_row,
    work_table,
)

if TYPE_CHECKING:
    from compute_ops.core.reconcile_types import Reconciliation, ReconciliationPayload
    from compute_ops.providers.vast.report_instance_source import ReportSource


def reconcile_payload(
    source: ReportSource,
    report: Reconciliation,
    now: float,
) -> ReconciliationPayload:
    """Return everything reconciliation found, as structured output carries it."""
    return {
        "unattributable": [entry_of(view) for view in report.unattributable],
        "vanished": [entry_of(view) for view in report.vanished],
        "unclear_attempts": [attempt.attempt_id for attempt in report.unclear_attempts],
        "orphaned_host_keys": [describe_key(key) for key in report.orphaned_host_keys],
        "interrupted": [operation_entry(work) for work in report.interrupted],
        "active": [operation_entry(work) for work in report.active],
        "live": live_costings(source, report.live, now),
    }


def reconcile_markdown(payload: ReconciliationPayload) -> str:
    """Render the reconciliation payload for a person reading a terminal."""
    lines = [summary_line(payload)]
    lines += category(payload["vanished"], "vanished", VANISHED_HEADING)
    lines += category(
        payload["unattributable"], "unattributable", UNATTRIBUTABLE_HEADING
    )
    unclear = listed(payload["unclear_attempts"])
    orphaned = listed(payload["orphaned_host_keys"])
    lines.append(f"unclear creation attempts: {unclear}")
    lines.append(f"orphaned host-key records: {orphaned}")
    stalled = work_table(payload["interrupted"], "interrupted — stopped unfinished")
    lines += stalled or ["interrupted operations: none"]
    lines += work_table(payload["active"], "active — running now, not an issue")
    if payload["live"]:
        rows = [live_row(entry) for entry in payload["live"]]
        lines += ["", "live", markdown_table(LIVE_HEADERS, rows)]
    return "\n".join(lines)
