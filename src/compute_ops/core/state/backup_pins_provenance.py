#!/usr/bin/env python3
# Capture the SQL evidence behind each known-hosts slot from the source snapshot.
"""Record what the database claims; never open a file or decide trust."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.pin_slots import slot_name

if TYPE_CHECKING:
    import sqlite3

_QUERY = (
    "SELECT p.slot, w.slot IS NOT NULL, k.endpoint, k.fingerprint, k.source, "
    "d.bootstrap_endpoint, d.bootstrap_fingerprint FROM pin_slot p "
    "LEFT JOIN host_key k ON k.slot = p.slot "
    "LEFT JOIN pin_write w ON w.slot = p.slot "
    "LEFT JOIN resource r ON r.slot = p.slot "
    "LEFT JOIN readiness d ON d.attempt_id = r.attempt_id "
    "WHERE k.slot IS NOT NULL OR w.slot IS NOT NULL ORDER BY p.slot"
)


@dataclass(frozen=True, slots=True)
class Provenance:
    """One slot with a recorded key or a pending write at capture.

    ``pending`` is a ``pin_write`` row. ``endpoint``, ``fingerprint`` and
    ``source`` come from ``host_key`` and are None without one. The bootstrap
    fields come from the owning instance's startup record, when it still
    exists, and are the only local evidence about the original endpoint.
    """

    slot: str
    pending: bool
    endpoint: str | None
    fingerprint: str | None
    source: str | None
    bootstrap_endpoint: str | None
    bootstrap_fingerprint: str | None


def capture_provenance(db: sqlite3.Connection) -> tuple[Provenance, ...]:
    """Read every recorded or pending slot, ascending, inside the open snapshot."""
    rows = db.execute(_QUERY)
    return tuple(Provenance(slot_name(row[0]), bool(row[1]), *row[2:]) for row in rows)
