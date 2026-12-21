#!/usr/bin/env python3
# Find pin files that no instance record or running deletion explains.
"""A removal is excused only by active work deleting exactly that instance."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.state.local_inventory import SlotState
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.state.local_inventory import Inventory, SlotRow
    from compute_ops.core.state.operation_observations import ObservedOperation
    from compute_ops.providers.base.identity import ResourceId


def _issue(name: str, ref: ResourceId | None) -> Issue:
    """Name the file always; name an instance only when a slot record does."""
    return Issue(
        IssueType.ORPHANED_HOST_KEY,
        provider=None if ref is None else ref.provider,
        kind=None if ref is None else ResourceKind.INSTANCE,
        ref=ref,
        pin_name=name,
        action=(
            f"No instance record explains pin file {name}; "
            "inspect it and remove it only if it is stale"
        ),
    )


def _finishing(ref: ResourceId, operations: Sequence[ObservedOperation]) -> bool:
    """Return whether running work owns a deletion of exactly this instance."""
    return any(
        item.liveness is Liveness.ACTIVE
        and any(
            intent.identity == ref and intent.kind is ResourceKind.INSTANCE
            for intent in item.work.deletions
        )
        for item in operations
    )


def _explained(
    row: SlotRow, held: set[ResourceId], operations: Sequence[ObservedOperation]
) -> bool:
    """Return whether a slot's file belongs to a record or a removal in progress."""
    if row.state is SlotState.ACTIVE:
        return row.instance in held
    return row.state is SlotState.REMOVING and _finishing(row.instance, operations)


def orphan_keys(
    inventory: Inventory, operations: Sequence[ObservedOperation]
) -> tuple[Issue, ...]:
    """Return pin files without an instance record; only exact running work excuses."""
    held = {
        item.target.identity
        for item in inventory.resources
        if item.target.kind is ResourceKind.INSTANCE
    }
    slots = {slot_name(row.slot): row for row in inventory.slots}
    found: list[Issue] = []
    for name in inventory.names:
        row = slots.get(name)
        if row is None:
            found.append(_issue(name, None))
        elif not _explained(row, held, operations):
            found.append(_issue(name, row.instance))
    return tuple(found)
