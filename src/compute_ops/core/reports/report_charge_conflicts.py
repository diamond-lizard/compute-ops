#!/usr/bin/env python3
# Withhold charges whose IDs or periods contradict each other.
"""Withhold charges whose IDs or periods contradict each other."""

from collections import defaultdict
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_charge_merge import merge_identical

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime
    from decimal import Decimal

    from compute_ops.core.reports.report_charge_types import ReportedCharge


def drop_same_id(records: Sequence[ReportedCharge]) -> list[ReportedCharge]:
    """Withhold every record whose ID is shared by contradictory postings."""
    counts: dict[str, int] = defaultdict(int)
    for record in records:
        if record.charge.provider_record_id is not None:
            counts[record.charge.provider_record_id] += 1
    return [
        record
        for record in records
        if record.charge.provider_record_id is None
        or counts[record.charge.provider_record_id] == 1
    ]


def _isolated(group: Sequence[ReportedCharge]) -> list[ReportedCharge]:
    ordered = sorted(group, key=lambda r: (r.charge.start, r.charge.end))
    clusters: list[list[ReportedCharge]] = []
    reach: datetime | None = None
    last: datetime | None = None
    for record in ordered:
        charge = record.charge
        if reach is not None and (charge.start < reach or charge.start == last):
            clusters[-1].append(record)
            reach = max(reach, charge.end)
        else:
            clusters.append([record])
            reach = charge.end
        last = charge.start
    return [cluster[0] for cluster in clusters if len(cluster) == 1]


def drop_overlaps(records: Sequence[ReportedCharge]) -> list[ReportedCharge]:
    """Withhold chains of overlapping periods within one category and currency."""
    groups: dict[tuple[str, str], list[ReportedCharge]] = defaultdict(list)
    for record in records:
        groups[(record.charge.category, record.charge.currency)].append(record)
    return [kept for group in groups.values() for kept in _isolated(group)]


def _order(record: ReportedCharge) -> tuple[datetime, datetime, str, str, Decimal, str]:
    charge = record.charge
    return (
        charge.start,
        charge.end,
        charge.category,
        charge.currency,
        charge.amount,
        charge.provider_record_id or "",
    )


def resolve(
    records: Sequence[ReportedCharge],
) -> tuple[tuple[ReportedCharge, ...], bool]:
    """Return a deterministic safe subset and whether nothing was withheld."""
    merged, unambiguous = merge_identical(records)
    kept = drop_overlaps(drop_same_id(merged))
    return tuple(sorted(kept, key=_order)), unambiguous and len(kept) == len(merged)
