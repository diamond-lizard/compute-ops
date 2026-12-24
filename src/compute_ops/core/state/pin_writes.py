#!/usr/bin/env python3
# Bracket an external file change with separate, short SQL transactions.
"""Persist the exact pending authority before permitting a pin file write."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.bootstrap import reserve_bootstrap
from compute_ops.core.state.pin_evidence import PendingPin, PinFile, PinRequest
from compute_ops.core.state.pin_instances import require_instance
from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sightings import record_sighting
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.verified_account import VerifiedAccount


def _check_previous(
    db: sqlite3.Connection,
    request: PinRequest,
    previous: PinFile,
) -> None:
    """Block unresolved writes, unclassified files and conflicting observations."""
    target = request.target
    if (
        previous.target.instance != target.instance
        or previous.target.slot != target.slot
        or pending_pin(db, target.slot) is not None
    ):
        message = "Inspect the correct slot and settle any pending pin write first"
        raise StateError(message)
    saved = host_key(db, target.slot)
    if previous.fingerprint is not None and (saved is None or previous != saved.file):
        message = "Conflicting pin evidence; do not overwrite the file"
        raise StateError(message)
    if (
        saved is not None
        and request.expected_fingerprint is not None
        and saved.file.target == target
        and saved.file.fingerprint != request.expected_fingerprint
    ):
        message = "Conflicting identity for the recorded endpoint"
        raise StateError(message)
    if request.attempt_id is not None and saved is not None:
        message = "Cannot bootstrap over recorded trust"
        raise StateError(message)


def insert_pending(db: sqlite3.Connection, request: PinRequest, at: int) -> PendingPin:
    """Commit the exact intent row under the current installation stamp."""
    target = request.target
    issued = stamp(db)
    db.execute(
        "INSERT INTO pin_write (slot, source, endpoint, expected_fingerprint, "
        "attempt_id, started_at, installation_id, started_revision) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            target.slot,
            request.source.value,
            target.endpoint,
            request.expected_fingerprint,
            request.attempt_id,
            at,
            issued.installation_id,
            issued.revision,
        ),
    )
    return PendingPin(request, at, issued)


def begin_pin(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    request: PinRequest,
    previous: PinFile,
    at: int,
) -> PendingPin:
    """Reserve an authorized change after inspection; commit before touching files."""
    target = request.target
    authorize(db, proof, target.instance.provider)
    checked_integer(at)
    instance = require_instance(db, target)
    _check_previous(db, request, previous)
    if request.attempt_id is not None:
        if instance.attempt_id != request.attempt_id:
            message = "Bootstrap must match the original instance attempt"
            raise StateError(message)
        reserve_bootstrap(db, request.attempt_id, target, at)
    # Every endpoint pinned here was just read from that instance's own record.
    record_sighting(db, target.instance, ResourceKind.INSTANCE, at)
    return insert_pending(db, request, at)
