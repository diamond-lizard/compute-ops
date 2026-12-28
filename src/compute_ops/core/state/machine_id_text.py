#!/usr/bin/env python3
# Imported by compute_ops.core.state.machine_ids to read the text form.
"""A refusal names the faulty part, escaped and cut if it is very long."""

from typing import Final

from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.schema import MAX_INTEGER

_SHOWN: Final = 40
_DIGITS: Final = len(str(MAX_INTEGER))


def shortened(text: str) -> str:
    """Return the text escaped and, if very long, cut with a mark."""
    if len(text) <= _SHOWN:
        return line_safe(text)
    return f"{line_safe(text[:_SHOWN])}..."


def _number(text: str) -> int:
    """Return the number written in ASCII digits, or 0 if it is not usable."""
    # The length is checked first, so that no very long text is converted.
    digits = len(text) <= _DIGITS and text.isascii() and text.isdigit()
    number = int(text) if digits else 0
    return number if number <= MAX_INTEGER else 0


def _part(part: str, position: int) -> tuple[int, int]:
    """Read one number or ``low-high`` with both ends included."""
    if not part:
        message = f"Part {position} of the machine numbers is empty"
        raise ValueError(message)
    low, dash, high = part.partition("-")
    first = _number(low)
    last = _number(high) if dash else first
    if not first or not last:
        message = (
            f"'{shortened(part)}' is not a machine number or a range such as 10-20; "
            f"numbers run from 1 to {MAX_INTEGER}"
        )
        raise ValueError(message)
    if first > last:
        message = f"The range '{shortened(part)}' ends below its start"
        raise ValueError(message)
    return first, last


def parsed_ranges(text: str) -> tuple[tuple[int, int], ...]:
    """Return the ranges named by parts separated by commas, as written."""
    return tuple(
        _part(part, position) for position, part in enumerate(text.split(","), 1)
    )
