#!/usr/bin/env python3
# Persist a rental's first-use host-key bootstrap in separate short transactions.
"""No SQL connection or installation grant is held while ssh runs between steps."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.pin_refusal import reserve_or_close
from compute_ops.core.state.bootstrap import record_ssh
from compute_ops.core.state.pin_evidence import PinFile, PinRequest, PinTarget
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_sync import read_synced_pin, reuse_slot
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.core.state.pins import pending_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.readiness_deadlines import Deadline
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.pin_evidence import PendingPin
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Bootstrap:
    """The committed first-use intent and its slot file, valid under the writer."""

    pending: PendingPin
    known_hosts: Path


def _intent(
    db: sqlite3.Connection, proof: VerifiedAccount, request: PinRequest, at: int
) -> tuple[PendingPin, bool]:
    """Commit the intent once; return it with whether this call created it."""
    target = request.target
    saved = pending_pin(db, target.slot)
    if saved is None:
        return begin_pin(db, proof, request, PinFile(target, None), at), True
    if saved.request != request:
        message = "A different pin write is pending for this slot; inspect it first"
        raise StateError(message)
    return saved, False


def begin_bootstrap(run: RentalRun, instance: Resource, endpoint: str) -> Bootstrap:
    """Commit the intent, then create the slot file, in two separate steps.

    A pending intent from an earlier run resumes onto its slot file, or a new
    one; a fresh intent never reuses an entry. Nothing is held on return.
    """
    if instance.slot is None:
        message = "The instance has no pin slot to bootstrap"
        raise StateError(message)
    target = PinTarget(instance.target.identity, instance.slot, endpoint)
    request = PinRequest(target, attempt_id=instance.attempt_id)
    at = run.clock()
    with run.step(at) as db:
        pending, fresh = _intent(db, run.proof, request, at)
    if not fresh:
        known_hosts = reuse_slot(run.owner, target.slot)
        if known_hosts is not None:
            return Bootstrap(pending, known_hosts)
    return Bootstrap(pending, reserve_or_close(run, pending))


def record_connection(run: RentalRun, boot: Bootstrap) -> None:
    """Record, on its own, that ssh connected for this bootstrap."""
    at = run.clock()
    with run.step(at) as db:
        record_ssh(db, run.proof, boot.pending, at)


def read_bootstrap_pin(run: RentalRun, boot: Bootstrap, reader: Reader) -> PinFile:
    """Read the slot file back and sync it; any refusal records no trust."""
    seen = read_synced_pin(run.owner, boot.pending.request.target, reader)
    if seen.fingerprint is None:
        message = "ssh connected but the slot file holds no host key; inspect it"
        raise StateError(message)
    return seen


def commit_bootstrap_pin(
    run: RentalRun, boot: Bootstrap, seen: PinFile | None, stage: Deadline
) -> bool:
    """Trust the key unless the deadline passes before the write, else close it."""
    at = run.clock()
    with run.step(at) as db:
        absent = PinFile(boot.pending.request.target, None)
        observed = absent if seen is None or stage.expired() else seen
        settle_pin(db, run.proof, boot.pending, observed, at)
    return observed is seen
