"""The status listing as the operator reads it.

The views and rows are the same live resources in the same order, handed
over separately because rows alone do not carry a resource's kind or
identifier. Rendering here keeps structured output exactly as it was.
"""

from collections.abc import Mapping, Sequence

from vast_engine.cost_report import money
from vast_engine.markdown_table import markdown_table
from vast_engine.reconcile_types import ResourceView

HEADERS = ("kind", "vast id", "machine", "price", "cost so far", "label")


def status_markdown(
    views: Sequence[ResourceView],
    rows: Sequence[Mapping[str, object]],
) -> str:
    """Render the status listing for a person reading a terminal."""
    if not rows:
        return "status — nothing is live"
    noun = "resource" if len(rows) == 1 else "resources"
    lines = [
        f"status — {len(rows)} live {noun}",
        "",
        markdown_table(HEADERS, _cells(views, rows)),
    ]
    lines += _commands(views, rows)
    return "\n".join(lines)


def _cells(
    views: Sequence[ResourceView],
    rows: Sequence[Mapping[str, object]],
) -> list[list[object]]:
    """Return every live resource as table cells."""
    return [
        [
            view.kind,
            view.vast_id,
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
    """Return the reach-and-retrieve block for every instance that has one."""
    grouped = [
        (view, row)
        for view, row in zip(views, rows, strict=True)
        if row.get("reach")
    ]
    if not grouped:
        return []
    lines = ["", "reach or retrieve:"]
    for view, row in grouped:
        lines.append(f"{view.kind} {view.vast_id}:")
        lines += [f"  {row[key]}" for key in ("reach", "fetch") if row.get(key)]
    return lines
