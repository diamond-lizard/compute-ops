#!/usr/bin/env python3
# Check that a restore does not release an unseen instance's own volume.
"""A real backup and restore, then the real command; wire and operator scripted."""

from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import DESTROY_VOLUME, desk, sent
from destroy_answers import LISTED
from destroy_records import fresh_rental
from destroy_support import site
from sighting_restore_support import backup, restore_over
from sighting_support import unseen

if TYPE_CHECKING:
    from pathlib import Path


def test_its_own_volume_is_not_deleted_after_a_restore(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place, unseen=True)
    restore_over(tmp_path, place, backup(place))
    assert unseen(place.access.root) == ["9"]
    at = desk(place, tmp_path, LISTED, LISTED, LISTED)
    at.replies = ["yes"]
    done = at.invoke(DESTROY_VOLUME, "vast:11")
    assert done.exit_code == 1
    assert "so its volume is kept" in done.stderr
    assert sent(at) == []
