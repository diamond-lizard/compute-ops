#!/usr/bin/env python3
# Check a backup holding a forgotten instance as ended preserves it.
"""Real backups, archiving and installation; only the answers are scripted."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import instance
from destroy_support import site
from resource_fixtures import absent, destroyed, live
from returned_adoption_checks import archived, rows
from returned_adoption_support import IDENTITY
from sighting_restore_support import backup, restore_over
from sighting_support import seen

from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("archive", [False, True])
def test_a_backup_holding_it_as_ended_is_installed_once_it_is_forgotten(
    tmp_path: Path, *, archive: bool
) -> None:
    place = site(tmp_path)
    found = instance(place, unseen=True)
    earlier = backup(place)
    seen(place, found)
    destroyed(place.bound, live(found))
    bound = place.bound
    with writer(bound.root) as owner:
        dispose(owner, bound.account, IDENTITY, 30)
    if archive:
        archived(place)
        assert rows(place, "SELECT count(*) FROM attempt") == [(0,)]
    ended = backup(place)
    assert isinstance(restore_over(tmp_path, place, earlier), Installed)
    assert isinstance(restore_over(tmp_path, place, ended), Refused)
    absent(place.bound, live(found), 40, forget=True)
    assert isinstance(restore_over(tmp_path, place, ended), Installed)
