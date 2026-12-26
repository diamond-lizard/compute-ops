#!/usr/bin/env python3
# Check a settled instance whose host-key file cannot be removed.
"""A directory where the file belongs makes the real disposal refuse."""

from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK, LIVE
from destroy_records import instance
from destroy_resume_support import VOLUME, KindPort, strand
from pin_support import slot_file
from port_support import at
from rent_lifecycle_support import Voices, rent_at, rows
from rent_preview_support import Scene, preview
from resource_fixtures import destroyed, live
from returned_listing_support import Listing, showing
from test_unseen_cleanup import DISK, MACHINE
from unseen_deleted_support import stuck, unconfirmed

from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def blocked(root: Path, native: str) -> Path:
    """Put a directory in the place of this instance's host-key file."""
    query = f"SELECT slot FROM pin_slot WHERE instance_id = '{native}'"  # noqa: S608
    ((slot,),) = rows(root, query)
    path = slot_file(root, int(str(slot)))
    path.mkdir()
    return path


def test_the_other_deletes_are_resumed_before_the_failure_is_told(
    tmp_path: Path,
) -> None:
    place = unconfirmed(tmp_path)
    strand(place, at("11", VOLUME))
    blocked(place.bound.root, "9")
    port = KindPort([ABSENT, LIVE], [ACK])
    found = preview(Scene(place.access, place.bound.account, port=port))
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    assert "non-regular" in found.detail
    assert port.sends == [("volume", "11")]


def after_a_deleted_one(place: Site, *, unseen: bool = False) -> None:
    """Destroy instance 7 for good, then record instance 9."""
    destroyed(place.bound, live(instance(place, "7")))
    instance(place, unseen=unseen)


def test_a_returned_instance_is_named_beside_the_failure(tmp_path: Path) -> None:
    place = unconfirmed(tmp_path, after_a_deleted_one)
    blocked(place.bound.root, "9")
    query = "SELECT label FROM attempt WHERE result_id = '7'"
    ((label,),) = rows(place.bound.root, query)
    scene = Scene(place.access, place.bound.account, port=KindPort([ABSENT]))
    scene.listing = Listing([showing(("7", str(label)))])
    found = preview(scene)
    assert isinstance(found, RentResult)
    assert found.status is Status.BLOCKED
    assert "non-regular" in found.detail
    assert "vast:7" in found.detail


def test_the_volume_cleanup_is_finished_and_later_rentals_go_on(
    tmp_path: Path,
) -> None:
    place, port = stuck(tmp_path)
    port.after = ABSENT
    entry = blocked(place.bound.root, "4242")
    with pytest.raises(StateError, match="non-regular"):
        rent_at(place, Voices(place.bound.root))
    assert port.sends == [MACHINE, DISK]
    entry.rmdir()
    later = Voices(place.bound.root, {"consent": "no"})
    assert rent_at(place, later, advance=False).status is Status.DECLINED
    assert port.sends == [MACHINE, DISK]
