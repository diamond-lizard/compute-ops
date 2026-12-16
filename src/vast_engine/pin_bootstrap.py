#!/usr/bin/env python3
# Persist a rental's first-use host-key bootstrap in separate short transactions.
"""No SQL connection or installation grant is held while ssh runs between steps."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.state.bootstrap import record_ssh
from vast_engine.state.pin_evidence import PinFile, PinRequest, PinTarget
from vast_engine.state.pin_files import read_pin
from vast_engine.state.pin_paths import slot_path
from vast_engine.state.pin_reserve import reserve_slot
from vast_engine.state.pin_settlement import settle_pin
from vast_engine.state.pin_writes import begin_pin
from vast_engine.state.pins import pending_pin
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from vast_engine.rental_run import RentalRun
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.pin_evidence import PendingPin
    from vast_engine.state.pin_files import Reader
    from vast_engine.state.resources import Resource


@dataclass(frozen=True, slots=True)
class Bootstrap:
    """The committed first-use intent and its slot file, valid under the writer."""

    pending: PendingPin
    known_hosts: Path


def _intent(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    request: PinRequest,
    at: int,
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

    An intent left pending by an earlier run is resumed with its slot file as it
    stands, or with a newly created one if the earlier run stopped before that;
    a fresh intent never reuses an existing entry. No connection or grant is
    held once this returns, and the intent exists before any file.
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
        known_hosts = slot_path(run.owner, target.slot)
        if known_hosts.exists():
            return Bootstrap(pending, known_hosts)
    return Bootstrap(pending, reserve_slot(run.owner, pending))


def record_connection(run: RentalRun, boot: Bootstrap) -> None:
    """Record, on its own, that ssh connected for this bootstrap."""
    at = run.clock()
    with run.step(at) as db:
        record_ssh(db, run.proof, boot.pending, at)


def settle_bootstrap(run: RentalRun, boot: Bootstrap, reader: Reader) -> PinFile:
    """Read the slot file back outside any transaction, then record its key.

    A key that cannot be read, or several keys, is a refusal and records no
    trust; so is a connection that left no key behind. The intent stays pending
    so a later run can resume.
    """
    seen = read_pin(run.owner, boot.pending.request.target, reader)
    if seen.fingerprint is None:
        message = "ssh connected but the slot file holds no host key; inspect it"
        raise StateError(message)
    at = run.clock()
    with run.step(at) as db:
        settle_pin(db, run.proof, boot.pending, seen, at)
    return seen
