#!/usr/bin/env python3
# Imported wherever a live composition needs the current time.
"""Read the wall clock in the unit stored records use."""

import time


def utc_microseconds() -> int:
    """Return the current time in integer UTC microseconds."""
    return time.time_ns() // 1000
