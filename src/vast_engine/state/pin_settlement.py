#!/usr/bin/env python3
# Reconcile an inspected pin file with its previously committed write intent.
"""Commit pin evidence and remove the corresponding pending marker together."""

import sqlite3

from vast_engine.state.attempts import authorize
from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.bootstrap import record_bootstrap_pin
from vast_engine.state.pin_evidence import PendingPin, PinFile
from vast_engine.state.pins import host_key, require_instance, still_pending
from vast_engine.state.schema import StateError
from vast_engine.state.values import checked_integer


def _save_pin(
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


def settle_pin(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    pending: PendingPin,
    observed: PinFile,
    at: int,
) -> None:
    """Apply verified file evidence or close an absent write without creating trust."""
    target = pending.request.target
    authorize(db, proof, target.instance.provider)
    require_instance(db, target)
    if observed.target != target:
        message = "Pin file does not match the requested instance, slot and endpoint"
        raise StateError(message)
    if not still_pending(db, pending):
        saved = host_key(db, target.slot)
        if (
            saved is not None
            and saved.issued == pending.issued
            and saved.file == observed
            and saved.source is pending.request.source
        ):
            return
        message = "No matching pending pin write"
        raise StateError(message)
    if observed.fingerprint is not None:
        _save_pin(db, pending, observed.fingerprint, checked_integer(at))
    db.execute("DELETE FROM pin_write WHERE slot = ?", (target.slot,))


def abandon_replacement(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    pending: PendingPin,
    observed: PinFile,
) -> None:
    """Cancel only an independent endpoint change that left the old file intact."""
    target = pending.request.target
    authorize(db, proof, target.instance.provider)
    require_instance(db, target)
    if pending.request.attempt_id is not None or not still_pending(db, pending):
        message = "Expected a pending independent pin replacement"
        raise StateError(message)
    saved = host_key(db, target.slot)
    if saved is None or saved.file != observed or observed.target == target:
        message = "Cannot verify the unchanged previous pin file"
        raise StateError(message)
    db.execute("DELETE FROM pin_write WHERE slot = ?", (target.slot,))
