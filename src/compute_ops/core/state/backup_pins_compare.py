#!/usr/bin/env python3
# Compare captured SQL provenance with the copied files and what was read from them.
"""Report contradictions at capture; never repair them or treat them as trust."""

from typing import TYPE_CHECKING

from compute_ops.core.state.backup_manifest_types import MAX_ENTRIES
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.state.backup_manifest_records import (
        DiscrepancyKind,
        PinRecord,
    )
    from compute_ops.core.state.backup_pins_provenance import Provenance
    from compute_ops.core.state.backup_pins_readings import Reading

type Finding = tuple[str, DiscrepancyKind]


def _failure(reading: Reading | None) -> Iterator[DiscrepancyKind]:
    if reading is not None and reading.failure is not None:
        yield reading.failure


def _bootstrap(item: Provenance) -> Iterator[DiscrepancyKind]:
    """Contradictions among local records of the original bootstrap only."""
    if item.source != "bootstrap":
        return
    if item.bootstrap_fingerprint not in (None, item.fingerprint):
        yield "fingerprint_mismatch"
    if item.bootstrap_endpoint not in (None, item.endpoint):
        yield "endpoint_mismatch"


def _recorded(
    item: Provenance, size: int | None, reading: Reading | None
) -> Iterator[DiscrepancyKind]:
    yield from _failure(reading)
    if item.pending:
        yield "pending_write"
    elif not size:
        yield "missing_file"
    elif reading is not None and reading.fingerprint not in (None, item.fingerprint):
        yield "fingerprint_mismatch"
    yield from _bootstrap(item)


def compare(
    recorded: tuple[Provenance, ...],
    pins: tuple[PinRecord, ...],
    readings: dict[str, Reading],
) -> tuple[Finding, ...]:
    """Return sorted (slot, kind) findings, with no duplicates.

    An empty or absent file means no key. A pending write suppresses the
    missing and fingerprint checks, which an unsettled change cannot meet.
    The bootstrap checks apply only to a bootstrap-sourced key whose startup
    record still exists. No remote or live endpoint evidence is assumed.
    """
    sizes = {pin.slot: pin.size for pin in pins}
    known = {item.slot for item in recorded}
    found: set[Finding] = set()
    for item in recorded:
        kinds = _recorded(item, sizes.get(item.slot), readings.get(item.slot))
        found.update((item.slot, kind) for kind in kinds)
    for slot, size in sizes.items():
        if slot not in known and size:
            found.add((slot, "unrecorded_file"))
            found.update((slot, kind) for kind in _failure(readings.get(slot)))
    if len(found) > MAX_ENTRIES:
        message = "Too many known-hosts discrepancies for one backup manifest"
        raise StateError(message)
    return tuple(sorted(found))
