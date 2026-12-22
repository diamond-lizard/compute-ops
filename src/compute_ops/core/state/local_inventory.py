#!/usr/bin/env python3
# Describe all recorded resources, pin slots and known-hosts names for one frame.
"""SQL rows are read first; directory names follow once the transaction closed."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.pin_paths import entry_names, pinned_hosts
from compute_ops.core.state.report_resolution import RecoveryFacts, recovery_facts
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.resources import Resource


class SlotState(StrEnum):
    """Lifecycle of a pin reservation, as stored."""

    ACTIVE = "active"
    REMOVING = "removing"
    RETIRED = "retired"


@dataclass(frozen=True, slots=True)
class SlotRow:
    """One pin reservation, including tombstones that still reserve a name."""

    slot: int
    instance: ResourceId
    state: SlotState
    allocated_at: int


@dataclass(frozen=True, slots=True)
class Inventory:
    """Compared as one value with the rest of a frame.

    ``facts`` holds retention and recovery resolutions read in the same snapshot.
    """

    resources: tuple[Resource, ...]
    slots: tuple[SlotRow, ...]
    names: tuple[str, ...]
    facts: RecoveryFacts = field(default_factory=RecoveryFacts)


@dataclass(frozen=True, slots=True)
class Stored:
    """The SQL half of an inventory, captured inside a read transaction."""

    resources: tuple[Resource, ...]
    slots: tuple[SlotRow, ...]
    facts: RecoveryFacts = field(default_factory=RecoveryFacts)

    def listed(self, tree: Installation) -> Inventory:
        """Add the known-hosts entry names; call only after SQL has closed."""
        with pinned_hosts(tree) as hosts:
            names = entry_names(hosts)
        return Inventory(self.resources, self.slots, names, self.facts)


def stored(db: sqlite3.Connection) -> Stored:
    """Read all resources and all pin slots, ordered by their keys."""
    rows = db.execute(
        "SELECT slot, provider, instance_id, state, allocated_at "
        "FROM pin_slot ORDER BY slot"
    )
    slots = tuple(
        SlotRow(row[0], ResourceId(row[1], row[2]), SlotState(row[3]), row[4])
        for row in rows
    )
    return Stored(recorded_all(db), slots, recovery_facts(db))
