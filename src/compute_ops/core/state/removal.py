#!/usr/bin/env python3
# Retire trust in two phases around a separately synchronized file removal.
"""Remove local evidence by exact key without unlinking anything inside SQLite."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.pin_replace_sibling import sibling_name
from compute_ops.core.state.pin_slots import PinInventory, slot_name
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.slot_agreement import require_matching_record
from compute_ops.core.state.transactions import Stamp, stamp
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Disposal:
    """A reserved pin file to remove under the same installation and writer lock."""

    instance: ResourceId
    slot: int
    observed: Stamp


def pending_disposal(db: sqlite3.Connection, instance: ResourceId) -> Disposal | None:
    """Recover local work after an interruption without attempting another delete."""
    row = db.execute(
        "SELECT slot FROM pin_slot WHERE provider = ? AND instance_id = ? "
        "AND state = 'removing'",
        (instance.provider, instance.native_id),
    ).fetchone()
    return None if row is None else Disposal(instance, row[0], stamp(db))


def queue_disposal(db: sqlite3.Connection, slot: int) -> None:
    """Drop an active slot's saved host key and queue its file for removal."""
    db.execute("DELETE FROM pin_write WHERE slot = ?", (slot,))
    db.execute("DELETE FROM host_key WHERE slot = ?", (slot,))
    db.execute("UPDATE pin_slot SET state = 'removing' WHERE slot = ?", (slot,))


def remove_record(db: sqlite3.Connection, target: TargetCheck) -> None:
    """Remove exactly the settled record and queue any instance pin for disposal.

    A record which does not fit its host key or attempt raises
    ``DamagedRecordError``.
    """
    require_matching_record(db, target.identity, target.kind)
    db.execute(
        "DELETE FROM resource WHERE provider = ? AND kind = ? AND native_id = ?",
        target.key,
    )
    if target.kind is ResourceKind.VOLUME:
        return
    key = (target.identity.provider, target.identity.native_id)
    row = db.execute(
        "SELECT slot FROM pin_slot WHERE provider = ? AND instance_id = ? "
        "AND state = 'active'",
        key,
    ).fetchone()
    if row is not None:
        queue_disposal(db, row[0])


def retire_slot(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    disposal: Disposal,
    files: PinInventory,
) -> None:
    """Finish only after the caller synced the directory and rechecked absence."""
    instance = disposal.instance
    authorize(db, proof, instance.provider)
    row = db.execute(
        "SELECT state FROM pin_slot "
        "WHERE provider = ? AND instance_id = ? AND slot = ?",
        (instance.provider, instance.native_id, disposal.slot),
    ).fetchone()
    if row == ("retired",):
        return
    if row != ("removing",) or disposal.observed != stamp(db):
        message = "Stale or invalid pin disposal; recheck the installation"
        raise StateError(message)
    leftover = {slot_name(disposal.slot), sibling_name(disposal.slot)}
    if leftover & files.names:
        message = "Pin file still exists; finish local disposal first"
        raise StateError(message)
    db.execute("UPDATE pin_slot SET state = 'retired' WHERE slot = ?", (disposal.slot,))
