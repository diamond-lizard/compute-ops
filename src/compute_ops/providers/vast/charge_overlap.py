#!/usr/bin/env python3
# Withhold charge observations that cannot be added without overlap.
"""Deduplicate repeated postings and reject conflicting ledger intervals."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from compute_ops.providers.base.provider_ledger import Charge


def nonoverlapping_charges(charges: Iterable[Charge]) -> tuple[Charge, ...]:
    """Deduplicate identical postings, withholding competing periods or IDs."""
    ordered = sorted(set(charges), key=lambda charge: (charge.start, charge.end))
    seen_ids: set[str] = set()
    conflicting_ids: set[str] = set()
    for charge in ordered:
        key = charge.provider_record_id
        if key is None:
            continue
        if key in seen_ids:
            conflicting_ids.add(key)
        seen_ids.add(key)
    unique: list[Charge] = []
    candidate: Charge | None = None
    end: datetime | None = None
    last_start: datetime | None = None
    for charge in ordered:
        if end is not None and (charge.start < end or charge.start == last_start):
            candidate = None
            end = max(end, charge.end)
            continue
        if (
            candidate is not None
            and candidate.provider_record_id not in conflicting_ids
        ):
            unique.append(candidate)
        candidate, end, last_start = charge, charge.end, charge.start
    if candidate is not None and candidate.provider_record_id not in conflicting_ids:
        unique.append(candidate)
    return tuple(unique)
