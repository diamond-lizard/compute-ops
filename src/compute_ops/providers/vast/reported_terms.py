#!/usr/bin/env python3
# Decode the hourly price and allocated disk from a Vast instance record.
"""A missing, unreadable or negative value is absent; decoding never raises."""

from typing import TYPE_CHECKING

from compute_ops.core.reported_terms import ReportedTerms
from compute_ops.providers.vast.quote_prices import published_rate
from compute_ops.providers.vast.wire_numbers import exact

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record


def reported_terms(record: Record) -> ReportedTerms:
    """Return the record's total USD per hour and its disk space in GiB."""
    disk = exact(record.get("disk_space"))
    if disk is not None and disk < 0:
        disk = None
    return ReportedTerms(published_rate(record, "dph_total", "hour"), disk)
