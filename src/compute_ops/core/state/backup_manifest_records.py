#!/usr/bin/env python3
# Entry records of the backup manifest; imported, never run.
"""Pin, table and discrepancy entries; none holds a path or a raw credential."""

from typing import Literal

from compute_ops.core.state.backup_manifest_types import (
    Count,
    Digest,
    SlotName,
    Strict,
    TableName,
)

type DiscrepancyKind = Literal[
    "missing_file",
    "unrecorded_file",
    "unreadable_file",
    "malformed_file",
    "fingerprint_mismatch",
    "pending_write",
    "endpoint_mismatch",
]


class PinRecord(Strict):
    """One captured known-hosts file, named by its slot, with size and digest."""

    slot: SlotName
    size: Count
    digest: Digest


class TableEvidence(Strict):
    """SHA-256 digest of one table's canonical row inventory at capture."""

    name: TableName
    digest: Digest


class Discrepancy(Strict):
    """Pin evidence missing or contradictory at capture, reported, never trusted.

    It is independent of ``PinRecord``: a slot may have both a captured file and
    a contradiction, or a contradiction with no file at all.
    """

    slot: SlotName
    kind: DiscrepancyKind


def ordering_key(entry: PinRecord | TableEvidence | Discrepancy) -> tuple[str, ...]:
    """Return the key a manifest list must be strictly ascending by."""
    match entry:
        case TableEvidence():
            return (entry.name,)
        case PinRecord():
            return (entry.slot,)
        case Discrepancy():
            return (entry.slot, entry.kind)
