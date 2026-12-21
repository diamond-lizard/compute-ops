"""The status listing as the operator reads it.

The views and rows are the same live resources in the same order, handed
over separately because rows alone do not carry a resource's kind or
identifier. Rendering here keeps structured output exactly as it was.
Running work is listed beneath the resources and is never an issue.
"""

from typing import TYPE_CHECKING

from compute_ops.core.markdown_table import markdown_table
from compute_ops.providers.vast.cost_report import money
from compute_ops.providers.vast.reconcile_tables import work_table

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from compute_ops.core.reconcile_types import ResourceView

HEADERS = ("kind", "vast id", "machine", "price", "cost so far", "label")
ACTIVE_HEADING = "active — running now, not an issue"


def status_markdown(
    views: Sequence[ResourceView],
    rows: Sequence[Mapping[str, object]],
    active: Sequence[Mapping[str, object]] = (),
) -> str:
    """Render the status listing for a person reading a terminal."""
    if not rows:
        lines = ["status — nothing is live"]
    else:
        noun = "resource" if len(rows) == 1 else "resources"
        lines = [
            f"status — {len(rows)} live {noun}",
            "",
            markdown_table(HEADERS, _cells(views, rows)),
        ]
        lines += _commands(views, rows)
    lines += work_table(active, ACTIVE_HEADING)
    return "\n".join(lines)


def _cells(
    views: Sequence[ResourceView],
    rows: Sequence[Mapping[str, object]],
) -> list[list[object]]:
    """Return every live resource as table cells."""
    return [
        [
            view.kind.value,
            view.ref.native_id,
            row.get("machine_id"),
            money(row.get("price_per_hour")),
            row.get("cost_estimate") or "-",
            view.label,
        ]
        for view, row in zip(views, rows, strict=True)
    ]


def _commands(
    views: Sequence[ResourceView],
    rows: Sequence[Mapping[str, object]],
) -> list[str]:
    """Show only instances with a reach command."""
    lines: list[str] = []
    for view, row in zip(views, rows, strict=True):
        reach = row.get("reach")
        if not reach:
            continue
        if not lines:
            lines.extend(["", "reach:"])
        lines.append(f"{view.kind.value} {view.ref.native_id}:")
        if note := row.get("endpoint_note"):
            lines.append(f"  {note}")
        lines.append(f"  {reach}")
    return lines
