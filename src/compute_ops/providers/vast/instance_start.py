#!/usr/bin/env python3
# Read when vast.ai says an instance started, for cost estimates and previews.
"""A start time is provider evidence only, never something recorded locally."""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.wire_numbers import approximate

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record


def started_at(record: Record) -> float | None:
    """Return when vast.ai says an instance started, or None where it does not."""
    return approximate(record.get("start_date"))
