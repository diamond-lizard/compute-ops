#!/usr/bin/env python3
# Reserve never-used pin slots inside the transaction that records an instance.
"""Slot numbers are allocated from SQL evidence and checked against fresh files."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.state.pin_slots import PinSlotError, slot_name
from compute_ops.core.state.schema import MAX_INTEGER
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    from compute_ops.core.state.pin_slots import PinInventory
    from compute_ops.providers.base.identity import ResourceId


def next_slot(db: sqlite3.Connection, pins: PinInventory) -> int:
    """Exclude all allocated slots, including tombstones, and reject stray files."""
    last = db.execute("SELECT coalesce(max(slot), 0) FROM pin_slot").fetchone()[0]
    if last >= MAX_INTEGER:
        message = "Pin slots exhausted; cannot allocate another instance"
        raise PinSlotError(message)
    slot = checked_integer(last) + 1
    if slot_name(slot) in pins.names:
        message = "Next pin path is occupied; reconcile the existing evidence"
        raise PinSlotError(message)
    return slot


def allocate_slot(
    db: sqlite3.Connection,
    instance: ResourceId,
    pins: PinInventory | None,
    at: int,
) -> int:
    """Reserve a never-used slot in the transaction recording this instance."""
    if pins is None:
        message = "No verified pin directory inventory"
        raise PinSlotError(message)
    slot = next_slot(db, pins)
    try:
        db.execute(
            "INSERT INTO pin_slot (slot, provider, instance_id, state, allocated_at) "
            "VALUES (?, ?, ?, 'active', ?)",
            (slot, instance.provider, instance.native_id, at),
        )
    except sqlite3.IntegrityError as error:
        message = "Conflicting pin reservation; reconcile before recording the instance"
        raise PinSlotError(message) from error
    return slot
