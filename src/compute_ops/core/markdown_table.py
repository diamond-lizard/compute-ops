"""One markdown table, padded to read well in a terminal.

Left-aligned throughout: these are listings to scan, not numbers to sum.
A missing value becomes a dash rather than Python's "None", and any pipe
inside a cell is escaped so it cannot break the table's own framing.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


def markdown_table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    """Return the headers and rows as one padded markdown table."""
    body = [[_cell(value) for value in row] for row in rows]
    widths = [
        max(len(header), max((len(row[column]) for row in body), default=0))
        for column, header in enumerate(headers)
    ]
    lines = [_line(headers, widths), _rule(widths)]
    lines += [_line(row, widths) for row in body]
    return "\n".join(lines)


def _line(cells: Sequence[str], widths: Sequence[int]) -> str:
    """Return one padded table line."""
    padded = (cell.ljust(width) for cell, width in zip(cells, widths, strict=True))
    return "| " + " | ".join(padded) + " |"


def _rule(widths: Sequence[int]) -> str:
    """Return the divider line between a table's header and its body."""
    return "| " + " | ".join("-" * width for width in widths) + " |"


def _cell(value: object) -> str:
    """Return one value as cell text, missing values included."""
    text = "-" if value is None else str(value)
    return text.replace("|", "\\|")
