#!/usr/bin/env python3
# Check that a restore which lost a released attempt cannot hide its instance.
"""Real backup, release, installation and recovery completion on disposable state."""

from typing import TYPE_CHECKING

import pytest
from destroy_support import site
from recovery_site_checks import complete
from rent_preview_support import preview
from restore_admitted_support import corrupt_database
from restore_install_script import Script
from returned_adoption_support import release
from returned_listing_support import showing
from returned_scene_support import scene_for
from sighting_restore_support import backup, restore_over
from test_rent_admission import Talk, run
from unrecorded_support import blocked

from compute_ops.core.recovery.install_kinds import Decision
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.rent_preview import Preview
from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("unreadable", [False, True], ids=["readable", "lost"])
def test_the_restored_state_still_stops_for_the_released_instance(
    tmp_path: Path, *, unreadable: bool
) -> None:
    place = site(tmp_path)
    older = backup(place)
    label = release(place)
    if unreadable:
        corrupt_database(place.bound.root)
    script = Script(place.bound.root)
    assert isinstance(restore_over(tmp_path, place, older, script), Installed)
    assert (Decision.UNCERTAINTY in script.asked) is unreadable
    complete(place)
    assert "no current record" in blocked(place, ("88", label))
    talk = Talk(scene_for(place, showing(("88", label))))
    assert run(talk, advance=True).status is Status.BLOCKED
    assert (talk.sends, talk.asked) == ([], [])


def test_a_restored_state_shows_unlabelled_instances_without_blocking(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    older = backup(place)
    assert isinstance(restore_over(tmp_path, place, older), Installed)
    complete(place)
    found = preview(scene_for(place, showing(("5", None))))
    assert isinstance(found, Preview)
    (note,) = found.notes
    assert "vast:5 (no label)" in note
    assert "which a restored backup does not hold" in note
