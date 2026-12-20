#!/usr/bin/env python3
# Find pin files that no instance record explains, qualified by their slot.
"""A removal in flight under running work is excused; a leftover never is."""

from typing import TYPE_CHECKING

from compute_ops.core.reconcile_work_types import OrphanedKey
from compute_ops.core.state.local_inventory import SlotState
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state.local_inventory import Inventory, SlotRow
    from compute_ops.providers.base.identity import ResourceId


def _orphan(row: SlotRow, held: set[ResourceId], *, busy: bool) -> bool:
    """Return whether a slot's file has no instance record to belong to."""
    if row.state is SlotState.ACTIVE:
        return row.instance not in held
    return not (row.state is SlotState.REMOVING and busy)


def orphaned(inventory: Inventory, *, busy: bool) -> tuple[OrphanedKey, ...]:
    """Return pin files without an instance record; a removal in flight is excused."""
    held = {
        item.target.identity
        for item in inventory.resources
        if item.target.kind is ResourceKind.INSTANCE
    }
    slots = {slot_name(row.slot): row for row in inventory.slots}
    found: list[OrphanedKey] = []
    for name in inventory.names:
        row = slots.get(name)
        if row is None:
            found.append(OrphanedKey(name, None))
        elif _orphan(row, held, busy=busy):
            found.append(OrphanedKey(name, row.instance))
    return tuple(found)
