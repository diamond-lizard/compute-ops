#!/usr/bin/env python3
# Imported by adoption writes: refuse early what pin disposal would refuse late.
"""Nothing is changed here; a bad entry is found before any record is removed."""

from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.pin_allocation import next_slot
from compute_ops.core.state.pin_paths import pinned_hosts, writer_tree
from compute_ops.core.state.pin_replace_sibling import sibling_name
from compute_ops.core.state.pin_slots import inspect_pins, slot_name
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.slot_agreement import require_matching_record
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterable

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.providers.base.identity import ResourceId

_SLOTS = (
    "SELECT slot FROM pin_slot WHERE provider = ? AND instance_id = ? "
    "AND state <> 'retired'"
)


def _check(tree: Installation, refs: Iterable[ResourceId]) -> None:
    slots: list[int] = []
    with snapshot(tree) as db:
        for ref in refs:
            require_matching_record(db, ref, ResourceKind.INSTANCE)
            key = (ref.provider, ref.native_id)
            slots.extend(row[0] for row in db.execute(_SLOTS, key))
    with pinned_hosts(tree) as hosts:
        for slot in slots:
            hosts.lookup(slot_name(slot))
            hosts.lookup(sibling_name(slot))
    files = inspect_pins(tree.path.parent)
    with snapshot(tree) as db:
        next_slot(db, files)


def require_disposable(owner: WriterLock, instances: Iterable[ResourceId]) -> None:
    """Refuse, before anything is written, pin files that could not be disposed of.

    Checks each instance's saved record against its slot, its slot file and
    replacement sibling, the directory inventory and that the next slot's name
    is free.
    """
    try:
        with writer_tree(owner) as tree:
            _check(tree, instances)
    except (StateError, OSError) as error:
        message = f"{error}; nothing was changed"
        raise StateError(message) from error
