#!/usr/bin/env python3
# Lay out the reconcile report's tables and one-line lists as markdown.
"""Tables appear only for categories holding something; the rest stay one line."""

from typing import TYPE_CHECKING

from vast_engine.cost_report import money
from vast_engine.markdown_table import markdown_table

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

RESOURCE_HEADERS = ("kind", "vast id", "machine", "label")
LIVE_HEADERS = ("kind", "vast id", "machine", "price", "cost so far", "label")
WORK_HEADERS = ("operation", "stage", "provider", "attempts", "targets")
WORK_KEYS = ("operation", "stage", "provider", "attempts", "targets")
VANISHED_HEADING = "vanished — recorded here, absent from vast.ai's account"
UNATTRIBUTABLE_HEADING = (
    "unattributable — labelled speakjump-ops's, recorded in no state here"
)


def category(
    entries: list[dict[str, object]],
    name: str,
    heading: str,
) -> list[str]:
    """Return a table for a non-empty category, or one 'none' line."""
    if not entries:
        return [f"{name}: none"]
    rows = [resource_row(entry) for entry in entries]
    return ["", heading, markdown_table(RESOURCE_HEADERS, rows)]


def resource_row(entry: Mapping[str, object]) -> list[object]:
    """Return one resource entry as table cells."""
    return [
        entry.get("kind"),
        entry.get("vast_id"),
        entry.get("machine_id"),
        entry.get("label"),
    ]


def live_row(entry: Mapping[str, object]) -> list[object]:
    """Return one live entry as table cells."""
    return [
        entry.get("kind"),
        entry.get("vast_id"),
        entry.get("machine_id"),
        money(entry.get("price_per_hour")),
        entry.get("cost_estimate") or "-",
        entry.get("label"),
    ]


def work_table(entries: Sequence[Mapping[str, object]], heading: str) -> list[str]:
    """Return a table of operations under a heading; nothing when there are none."""
    if not entries:
        return []
    rows = [[entry.get(name) for name in WORK_KEYS] for entry in entries]
    return ["", heading, markdown_table(WORK_HEADERS, [_flat(row) for row in rows])]


def _flat(row: Sequence[object]) -> list[object]:
    """Join list cells into one readable cell, '-' where there is nothing."""
    return [
        (", ".join(map(str, cell)) or "-") if isinstance(cell, list) else cell
        for cell in row
    ]


def listed(items: list[str]) -> str:
    """Return a sequence of identifiers as one line, or 'none'."""
    return ", ".join(str(item) for item in items) or "none"
