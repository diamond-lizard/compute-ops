#!/usr/bin/env python3
# Imported wherever a live composition needs or shows a recorded time.
"""Read the wall clock and show times, in the unit stored records use."""

import time
from datetime import UTC, datetime


def moment(microseconds: int) -> str:
    """Show an integer UTC microsecond time."""
    found = datetime.fromtimestamp(microseconds / 1_000_000, UTC)
    return found.isoformat(timespec="seconds")


def utc_microseconds() -> int:
    """Return the current time in integer UTC microseconds."""
    return time.time_ns() // 1000
