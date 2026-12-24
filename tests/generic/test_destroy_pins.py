#!/usr/bin/env python3
# Check that a destroyed instance's pin file is disposed of first, with make pytest.
"""The slot file goes before any other step on the instance, and again after."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, GONE, LIVE, deletes
from destroy_records import instance, pinned_instance
from destroy_support import destroy_instance, site
from fake_transport import ScriptedTransport, lost_connection
from pin_support import slot_file
from resource_fixtures import destroyed, live

from compute_ops.core.state.local_inventory import SlotState
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def slot_state(place: Site) -> SlotState:
    """Return the state of the only pin slot of the root."""
    (slot,) = observe(place.bound.root).inventory.slots
    return slot.state


def test_the_pin_file_is_gone_and_its_slot_retired_after_a_destruction(
    installed_site: Site,
) -> None:
    place = installed_site
    pinned_instance(place)
    assert slot_file(place.bound.root).exists()
    transport = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_instance(place, transport)
    assert deletes(transport.requests) == ["/api/v0/instances/9/"]
    assert not slot_file(place.bound.root).exists()
    assert slot_state(place) is SlotState.RETIRED


def test_an_earlier_interrupted_disposal_is_finished_before_anything_else(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    found = pinned_instance(place)
    destroyed(place.bound, live(found))
    assert slot_file(place.bound.root).exists()
    assert slot_state(place) is SlotState.REMOVING
    transport = ScriptedTransport([GONE])
    with pytest.raises(InstanceAbsentError, match="nothing to destroy"):
        destroy_instance(place, transport)
    assert not slot_file(place.bound.root).exists()
    assert slot_state(place) is SlotState.RETIRED


def test_an_unproven_destruction_keeps_the_pin_with_its_record(
    installed_site: Site,
) -> None:
    place = installed_site
    pinned_instance(place)
    transport = ScriptedTransport([LIVE, lost_connection()])
    with pytest.raises(AmbiguousOutcomeError, match="cannot tell"):
        destroy_instance(place, transport, place.plan(tries=1))
    assert slot_file(place.bound.root).exists()
    assert slot_state(place) is SlotState.ACTIVE


def test_an_instance_without_a_pin_destroys_without_one(installed_site: Site) -> None:
    place = installed_site
    instance(place)
    destroy_instance(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    assert not slot_file(place.bound.root).exists()
    assert slot_state(place) is SlotState.RETIRED
