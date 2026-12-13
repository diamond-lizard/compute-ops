"""What the operator reads from a reconciliation.

The markdown is rendered from the very dictionary that structured output
carries, so the human view and the machine view can never disagree about
what was found. Categories usually empty stay single lines; only those
holding something become tables.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

from vast_engine.cost_report import entry_of, live_costings, money
from vast_engine.markdown_table import markdown_table
from vast_engine.reconcile_summary import summary_line
from vast_engine.reconcile_types import Reconciliation, ReconciliationPayload
from vast_engine.vast_client import VastClient

RESOURCE_HEADERS = ("kind", "vast id", "machine", "label")
LIVE_HEADERS = ("kind", "vast id", "machine", "price", "cost so far", "label")
VANISHED_HEADING = "vanished — recorded here, absent from vast.ai's account"
UNATTRIBUTABLE_HEADING = (
    "unattributable — labelled speakjump-ops's, claimed by neither workflow"
)


def _category(
    entries: list[dict[str, object]],
    name: str,
    heading: str,
) -> list[str]:
    """Return a table for a non-empty category, or one 'none' line."""
    if not entries:
        return [f"{name}: none"]
    rows = [_resource_row(entry) for entry in entries]
    return ["", heading, markdown_table(RESOURCE_HEADERS, rows)]


def reconcile_payload(
    client: VastClient,
    areas: Sequence[Path],
    report: Reconciliation,
    now: float,
) -> ReconciliationPayload:
    """Return everything reconciliation found, as structured output carries it."""
    return {
        "unattributable": [entry_of(view) for view in report.unattributable],
        "vanished": [entry_of(view) for view in report.vanished],
        "unclear_attempts": [
            attempt.attempt_id for attempt in report.unclear_attempts
        ],
        "orphaned_host_keys": [
            str(record.instance_vast_id) for record in report.orphaned_host_keys
        ],
        "live": live_costings(client, areas, report.live, now),
    }


def reconcile_markdown(payload: ReconciliationPayload) -> str:
    """Render the reconciliation payload for a person reading a terminal."""
    lines = [summary_line(payload)]
    lines += _category(payload["vanished"], "vanished", VANISHED_HEADING)
    lines += _category(
        payload["unattributable"], "unattributable", UNATTRIBUTABLE_HEADING
    )
    unclear = _listed(payload["unclear_attempts"])
    orphaned = _listed(payload["orphaned_host_keys"])
    lines.append(f"unclear creation attempts: {unclear}")
    lines.append(f"orphaned host-key records: {orphaned}")
    if payload["live"]:
        rows = [_live_row(entry) for entry in payload["live"]]
        lines += ["", "live", markdown_table(LIVE_HEADERS, rows)]
    return "\n".join(lines)


def _resource_row(entry: Mapping[str, object]) -> list[object]:
    """Return one resource entry as table cells."""
    return [
        entry.get("kind"),
        entry.get("vast_id"),
        entry.get("machine_id"),
        entry.get("label"),
    ]


def _live_row(entry: Mapping[str, object]) -> list[object]:
    """Return one live entry as table cells."""
    return [
        entry.get("kind"),
        entry.get("vast_id"),
        entry.get("machine_id"),
        money(entry.get("price_per_hour")),
        entry.get("cost_estimate") or "-",
        entry.get("label"),
    ]


def _listed(items: list[str]) -> str:
    """Return a sequence of identifiers as one line, or 'none'."""
    listed = ", ".join(str(item) for item in items)
    return listed or "none"
