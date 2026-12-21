#!/usr/bin/env python3
# Read rendered markdown back into lines and table cells for assertions.
"""Cells are split on the padded separator, which the renderer escapes inside values."""

import re
from typing import TYPE_CHECKING

from common_render_support import render

from compute_ops.core.reports.report_output import ReportMode

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import Report

UNESCAPED = re.compile(r"(?<!\\)\|")


def markdown(found: Report, mode: ReportMode = ReportMode.STATUS) -> str:
    """Render a report as markdown and return stdout."""
    return render(found, mode, as_json=False).text


def table_rows(text: str, heading: str) -> list[dict[str, str]]:
    """Return a section's table as one header-keyed mapping per row."""
    block = text.split(f"## {heading}\n\n", 1)[1].split("\n## ", 1)[0]
    lines = [line for line in block.splitlines() if line.startswith("| ")]
    cells = [[c.strip() for c in line[2:-2].split(" | ")] for line in lines]
    return [dict(zip(cells[0], row, strict=True)) for row in cells[2:]]


def pipe_counts(text: str) -> set[int]:
    """Count the unescaped pipes on every table line."""
    return {len(UNESCAPED.findall(x)) for x in text.splitlines() if x.startswith("| ")}
