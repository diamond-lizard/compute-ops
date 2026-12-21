#!/usr/bin/env python3
# Count equal charge postings once, flagging unidentifiable repeats.
"""Merge equal postings across sources; same-source ID-less repeats stay uncertain."""

from collections import defaultdict
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_charge_types import ChargeSource

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.reports.report_charge_types import ReportedCharge


def _content(record: ReportedCharge) -> tuple[object, ...]:
    charge = record.charge
    return (charge.category, charge.currency, charge.amount, charge.start, charge.end)


def _ambiguous(group: Sequence[ReportedCharge]) -> bool:
    """Whether one source may hold several postings it cannot tell apart."""
    for source in ChargeSource:
        ids = [r.charge.provider_record_id for r in group if r.source is source]
        anonymous = ids.count(None)
        if anonymous > 1 or (anonymous == 1 and len(ids) > 1):
            return True
    return False


def _merge_group(group: Sequence[ReportedCharge]) -> list[ReportedCharge]:
    named: dict[str, ReportedCharge] = {}
    for record in group:
        key = record.charge.provider_record_id
        if key is not None and (
            key not in named or record.source is ChargeSource.LEDGER
        ):
            named[key] = record
    if named:
        return list(named.values())
    return [max(group, key=lambda record: record.source is ChargeSource.LEDGER)]


def merge_identical(
    records: Sequence[ReportedCharge],
) -> tuple[list[ReportedCharge], bool]:
    """Count equal postings once, preferring a known ID and ledger provenance.

    Repeats with the same ID are one posting. A posting without an ID is merged
    across sources, but several ID-less repeats within one source may be distinct
    postings: one is kept, never summed, and the result is flagged as uncertain.
    """
    groups: dict[tuple[object, ...], list[ReportedCharge]] = defaultdict(list)
    for record in records:
        groups[_content(record)].append(record)
    merged = [kept for group in groups.values() for kept in _merge_group(group)]
    return merged, not any(_ambiguous(group) for group in groups.values())
