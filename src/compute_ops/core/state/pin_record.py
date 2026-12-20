#!/usr/bin/env python3
# Persist one independently verified host key for a pin slot.
"""Only the original bootstrap may affect readiness; replacements never do."""

from typing import TYPE_CHECKING

from compute_ops.core.state.bootstrap import record_bootstrap_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.pin_evidence import PendingPin


def save_pin(
    db: sqlite3.Connection,
    pending: PendingPin,
    fingerprint: str,
    at: int,
) -> None:
    """Update the current key; only original bootstrap may affect readiness."""
    request = pending.request
    target = request.target
    if request.attempt_id is not None:
        record_bootstrap_pin(db, request.attempt_id, target, fingerprint, at)
    elif request.expected_fingerprint != fingerprint:
        message = "Pin file does not match the independently verified fingerprint"
        raise StateError(message)
    db.execute(
        "INSERT INTO host_key (slot, endpoint, fingerprint, source, recorded_at, "
        "recorded_installation, started_revision) VALUES (?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(slot) DO UPDATE SET endpoint = excluded.endpoint, "
        "fingerprint = excluded.fingerprint, source = excluded.source, "
        "recorded_at = excluded.recorded_at, "
        "recorded_installation = excluded.recorded_installation, "
        "started_revision = excluded.started_revision",
        (
            target.slot,
            target.endpoint,
            fingerprint,
            request.source.value,
            at,
            pending.issued.installation_id,
            pending.issued.revision,
        ),
    )
