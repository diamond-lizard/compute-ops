#!/usr/bin/env python3
# Reconcile an inspected pin file with its previously committed write intent.
"""Commit pin evidence and remove the corresponding pending marker together."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.pin_instances import require_instance
from compute_ops.core.state.pin_record import save_pin
from compute_ops.core.state.pin_replace_pending import replacing
from compute_ops.core.state.pins import host_key, still_pending
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.pin_evidence import PendingPin, PinFile
    from compute_ops.providers.base.verified_account import VerifiedAccount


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
    if replacing(db, pending) is not None and (
        observed.fingerprint != pending.request.expected_fingerprint
    ):
        message = "A pending key replacement settles only on its verified new key"
        raise StateError(message)
    if observed.fingerprint is not None:
        save_pin(db, pending, observed.fingerprint, checked_integer(at))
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
