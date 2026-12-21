#!/usr/bin/env python3
# Settle an interrupted original bootstrap from its slot file, without connecting.
"""Only a verified file for the original instance can fill the missing pin fact."""

from enum import StrEnum
from typing import TYPE_CHECKING, NamedTuple

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_evidence import PinSource
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.pin_sync import read_synced_pin
from compute_ops.core.state.pins import pending_pin
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.pin_evidence import PendingPin
    from compute_ops.core.state.pin_files import Reader


class PinRepair(StrEnum):
    """What the rental's pending first-use pin write turned out to be."""

    NONE = "none"
    RECORDED = "recorded"
    ABSENT = "absent"
    REFUSED = "refused"


class Repair(NamedTuple):
    """The outcome for one pending write, with the reason when it was refused."""

    outcome: PinRepair
    detail: str = ""


def _pending(db: sqlite3.Connection, attempt_id: str) -> tuple[PendingPin | None, bool]:
    """Return the slot's pending write and whether it is exactly the original.

    Exact means an explicit bootstrap of this attempt, for the confirmed
    instance, its durable slot and its recorded endpoint, at the open SSH stage.
    """
    facts = readiness(db, attempt_id)
    stage = db.execute(
        "SELECT stage FROM operation WHERE op_id = ?", (facts.op_id,)
    ).fetchone()
    found = recorded(db, facts.instance, ResourceKind.INSTANCE)
    if stage[0] != "ssh" or found is None or found.slot is None:
        return None, False
    pending = pending_pin(db, found.slot)
    if pending is None:
        return None, False
    ask, target = pending.request, pending.request.target
    exact = (
        ask.source is PinSource.BOOTSTRAP
        and ask.attempt_id == attempt_id == found.attempt_id
        and (target.instance, target.slot) == (facts.instance, found.slot)
        and target.endpoint == facts.endpoint
    )
    return pending, exact


def repair_pin(run: RentalRun, attempt_id: str, reader: Reader) -> Repair:
    """Settle the original bootstrap intent from its slot file, locally only.

    Runs under the held writer and the current operation; it opens no new
    intent and never connects. A verified key becomes the bootstrap fact,
    verified absence closes the intent without trust, and an unsafe, unreadable,
    malformed or mismatched write stays pending and is reported.
    """
    run.owner.activity.require_current(run.attempt.op_id)
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        pending, exact = _pending(db, attempt_id)
    if pending is None:
        return Repair(PinRepair.NONE)
    if not exact:
        return Repair(PinRepair.REFUSED, "pending pin write is not the bootstrap")
    try:
        seen = read_synced_pin(run.owner, pending.request.target, reader)
    except PinSlotError as error:
        return Repair(PinRepair.REFUSED, str(error))
    at = run.clock()
    with run.step(at) as db:
        settle_pin(db, run.proof, pending, seen, at)
    found = seen.fingerprint is not None
    return Repair(PinRepair.RECORDED if found else PinRepair.ABSENT)
