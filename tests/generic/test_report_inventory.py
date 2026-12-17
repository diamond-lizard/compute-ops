#!/usr/bin/env python3
# Check resources, pin slots and known-hosts names inside observed report evidence.
"""Directory entries and slot rows take part in the same equality as other facts."""

from typing import TYPE_CHECKING

import pytest
from deletion_support import LIVE
from pin_support import pending_instance, removing_instance, slot_file
from state_support import ACCOUNT

from vast_engine.identity import ResourceKind
from vast_engine.state.local_inventory import SlotRow, SlotState
from vast_engine.state.locks import writer
from vast_engine.state.pin_disposal import dispose
from vast_engine.state.pin_reserve import reserve_slot
from vast_engine.state.pin_slots import slot_name
from vast_engine.state.schema import StateError
from vast_engine.state.snapshot_bracket import bracket
from vast_engine.state.snapshots import observe

if TYPE_CHECKING:
    from pathlib import Path


def test_evidence_lists_resources_slots_and_entry_names(tmp_path: Path) -> None:
    intent = pending_instance(tmp_path)
    assert observe(tmp_path).inventory.names == ()
    with writer(tmp_path) as owner:
        reserve_slot(owner, intent)
    found = observe(tmp_path).inventory
    keys = [(r.target.kind, r.target.identity.native_id) for r in found.resources]
    assert keys == [(ResourceKind.INSTANCE, "0009"), (ResourceKind.VOLUME, "0011")]
    assert found.slots == (SlotRow(1, LIVE.identity, SlotState.ACTIVE, 4),)
    assert found.names == (slot_name(1),)


def test_slot_tombstones_and_names_follow_disposal(tmp_path: Path) -> None:
    removing_instance(tmp_path)
    before = observe(tmp_path).inventory
    assert [item.state for item in before.slots] == [SlotState.REMOVING]
    assert before.names == (slot_name(1),)
    with writer(tmp_path) as owner:
        dispose(owner, ACCOUNT, LIVE.identity, 20)
    after = observe(tmp_path).inventory
    assert [item.state for item in after.slots] == [SlotState.RETIRED]
    assert after.names == ()
    assert [r.target.kind for r in after.resources] == [ResourceKind.VOLUME]


def test_an_entry_change_alone_invalidates_earlier_evidence(tmp_path: Path) -> None:
    intent = pending_instance(tmp_path)
    first = observe(tmp_path)
    with writer(tmp_path) as owner:
        reserve_slot(owner, intent)
    second = observe(tmp_path)
    assert second.observed == first.observed
    with pytest.raises(StateError, match="changed"):
        first.require_current(second)


def test_bracket_refuses_a_stray_entry_created_during_inventory(
    tmp_path: Path,
) -> None:
    pending_instance(tmp_path)

    def inventory(_: object) -> None:
        slot_file(tmp_path, 9).touch(mode=0o600)

    with pytest.raises(StateError, match="changed"):
        bracket(tmp_path, inventory)
