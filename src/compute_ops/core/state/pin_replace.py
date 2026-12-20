#!/usr/bin/env python3
# Replace a recorded host key in place, only through an explicit verified intent.
"""Pending replacement is never trust; only the verified old or new key resolves it."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.pin_instances import require_instance
from compute_ops.core.state.pin_replace_pending import replacing
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_writes import insert_pending
from compute_ops.core.state.pins import host_key, pending_pin, still_pending
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.pin_evidence import PendingPin, PinFile, PinRequest
    from compute_ops.providers.base.verified_account import VerifiedAccount


def begin_replacement(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    request: PinRequest,
    previous: PinFile,
    at: int,
) -> PendingPin:
    """Reserve a same-endpoint key change; commit before touching any file.

    ``previous`` must equal the recorded key exactly, ``request`` must carry
    an independently verified, different fingerprint for the same instance,
    slot and endpoint, and nothing else may be pending. A slot with no
    recorded key is refused: first use is bootstrap or ``begin_pin`` only.
    """
    target = request.target
    authorize(db, proof, target.instance.provider)
    checked_integer(at)
    require_instance(db, target)
    saved = host_key(db, target.slot)
    if (
        request.attempt_id is not None
        or previous.target != target
        or previous.fingerprint is None
        or previous.fingerprint == request.expected_fingerprint
        or saved is None
        or saved.file != previous
    ):
        message = "A replacement needs the exact recorded key and a different new key"
        raise StateError(message)
    if pending_pin(db, target.slot) is not None:
        message = "Settle the pending pin write before replacing the key"
        raise StateError(message)
    return insert_pending(db, request, at)


def settle_replacement(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    pending: PendingPin,
    observed: PinFile,
    at: int,
) -> None:
    """Record the new key once it is verified durable; repeat is a no-op."""
    target = pending.request.target
    if (
        observed.fingerprint is None
        or observed.fingerprint != pending.request.expected_fingerprint
    ):
        message = "Only the verified new key can settle a replacement"
        raise StateError(message)
    authorize(db, proof, target.instance.provider)
    require_instance(db, target)
    if pending_pin(db, target.slot) == pending and replacing(db, pending) is None:
        message = "Expected a pending key replacement"
        raise StateError(message)
    settle_pin(db, proof, pending, observed, at)


def cancel_replacement(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    pending: PendingPin,
    observed: PinFile,
) -> None:
    """Close a replacement only when the recorded old key is verified intact."""
    target = pending.request.target
    authorize(db, proof, target.instance.provider)
    require_instance(db, target)
    if not still_pending(db, pending):
        message = "No matching pending pin write"
        raise StateError(message)
    saved = replacing(db, pending)
    if saved is None or observed.fingerprint is None or observed != saved.file:
        message = "Cannot verify the unchanged previous key; do not cancel"
        raise StateError(message)
    db.execute("DELETE FROM pin_write WHERE slot = ?", (target.slot,))
