#!/usr/bin/env python3
# Make dynamic report text safe for one markdown line, cell or code span.
"""Control characters become visible escapes; printable text is never altered."""

import json
import re


def line_safe(value: object) -> str:
    """Return a value as one line of text, with a dash for a missing value."""
    text = "-" if value is None else str(value)
    return "".join(
        c if c.isprintable() else c.encode("unicode_escape").decode() for c in text
    )


def safe_row(*cells: object) -> tuple[str, ...]:
    """Return table cells made line-safe, a missing one shown as a dash."""
    return tuple(line_safe(cell) for cell in cells)


def plain(value: object) -> str | None:
    """Return a scalar as text and a nested provider value as sorted JSON."""
    if value is None:
        return None
    if isinstance(value, str | int | float):
        return str(value)
    return json.dumps(value, default=str, sort_keys=True)


def code(text: str) -> str:
    """Return a code span whose fence is longer than any backtick run inside."""
    safe = line_safe(text)
    longest = max((len(run) for run in re.findall(r"`+", safe)), default=0)
    fence = "`" * (longest + 1)
    return f"{fence} {safe} {fence}"
