"""Tests for discarding records of resources vast.ai no longer has."""

from typing import TYPE_CHECKING

from destroy_answers import EMPTY
from destroy_ledger import recorded
from destroy_records import instance, pinned_instance
from forget_support import forget
from pin_support import slot_file
from port_support import forget_absent
from resource_fixtures import adopted
from state_fixtures import viewed

from compute_ops.core.state.local_inventory import SlotState
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_one_vanished_kind_goes_and_the_same_number_of_another_stays(
    installed_site: Site,
) -> None:
    place = installed_site
    adopted(place.bound, "7", ResourceKind.INSTANCE)
    volume = adopted(place.bound, "7", ResourceKind.VOLUME)
    forgotten = forget_absent(place, ResourceKind.VOLUME, "7")
    assert forgotten == [f"volume record '{volume.target.label}'"]
    assert recorded(place) == (("instance", "7"),)


def test_an_instance_and_its_host_key_go_together_and_the_file_with_them(
    installed_site: Site,
) -> None:
    place = installed_site
    found = pinned_instance(place)
    forgotten = forget(place, ResourceKind.INSTANCE, 9, EMPTY, EMPTY)
    assert forgotten == [f"instance record '{found.target.label}'", "host-key record"]
    assert recorded(place) == ()
    assert not slot_file(place.bound.root).exists()
    (slot,) = observe(place.bound.root).inventory.slots
    assert slot.state is SlotState.RETIRED


def test_the_forgotten_state_is_what_a_fresh_reader_finds(installed_site: Site) -> None:
    place = installed_site
    instance(place)
    forget(place, ResourceKind.INSTANCE, 9, EMPTY, EMPTY)
    with viewed(place.bound.root) as db:
        assert recorded_all(db) == ()
        row = db.execute("SELECT count(*) FROM attempt").fetchone()
    assert row[0] == 1
