#!/usr/bin/env python3
# Read current and pending pin evidence without opening any external files.
"""Only an exact, uncontested match can support a connection."""

import sqlite3
from dataclasses import dataclass

from vast_engine.identity import ResourceId, ResourceKind
from vast_engine.state.bindings import VerifiedAccount, verify_account
from vast_engine.state.pin_evidence import (
    PendingPin,
    PinFile,
    PinRequest,
    PinSource,
    PinTarget,
)
from vast_engine.state.resources import Resource, recorded
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp, stamp


@dataclass(frozen=True, slots=True)
class HostKey:
    """The last recorded file, distinct from both live and historical evidence."""

    file: PinFile
    source: PinSource
    recorded_at: int
    issued: Stamp


def pending_pin(db: sqlite3.Connection, slot: int) -> PendingPin | None:
    """Read the exact outstanding intent, including its original installation."""
    row = db.execute(
        "SELECT provider, instance_id, endpoint, attempt_id, expected_fingerprint, "
        "started_at, installation_id, started_revision FROM pin_write "
        "JOIN pin_slot USING (slot) WHERE slot = ?",
        (slot,),
    ).fetchone()
    if row is None:
        return None
    target = PinTarget(ResourceId(row[0], row[1]), slot, row[2])
    request = PinRequest(target, row[3], row[4])
    return PendingPin(request, row[5], Stamp(row[6], row[7]))


def host_key(db: sqlite3.Connection, slot: int) -> HostKey | None:
    """Read the current record, not an assertion of trust or readiness."""
    row = db.execute(
        "SELECT provider, instance_id, endpoint, fingerprint, source, recorded_at, "
        "recorded_installation, started_revision FROM host_key "
        "JOIN pin_slot USING (slot) WHERE slot = ?",
        (slot,),
    ).fetchone()
    if row is None:
        return None
    target = PinTarget(ResourceId(row[0], row[1]), slot, row[2])
    evidence = PinFile(target, row[3])
    return HostKey(evidence, PinSource(row[4]), row[5], Stamp(row[6], row[7]))


def require_instance(db: sqlite3.Connection, target: PinTarget) -> Resource:
    """Reject orphaned slots and identifiers reassigned to another instance."""
    record = recorded(db, target.instance, ResourceKind.INSTANCE)
    if record is None or record.slot != target.slot:
        message = "No recorded instance for this pin slot"
        raise StateError(message)
    return record


def still_pending(db: sqlite3.Connection, pending: PendingPin) -> bool:
    """Distinguish settled writes from conflicting or uncommitted requests."""
    current = stamp(db)
    saved = pending_pin(db, pending.request.target.slot)
    if (
        pending.issued.installation_id != current.installation_id
        or pending.issued.revision >= current.revision
        or (saved is not None and saved != pending)
    ):
        message = "Missing, uncommitted or stale pin write"
        raise StateError(message)
    return saved is not None


def usable_pin(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    current: PinTarget,
    observed: PinFile,
) -> bool:
    """Compare an eligible live endpoint with the complete verified file evidence."""
    verify_account(db, proof)
    if current.instance.provider != proof.provider or current != observed.target:
        return False
    instance = recorded(db, current.instance, ResourceKind.INSTANCE)
    if not instance or instance.slot != current.slot or pending_pin(db, current.slot):
        return False
    saved = host_key(db, current.slot)
    return saved is not None and saved.file == observed
