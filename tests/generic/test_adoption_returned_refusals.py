#!/usr/bin/env python3
# Check keeping overrides no unfinished work and refuses what needs no keeping.
"""Real state throughout; the provider listing and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from adoption_recovery_support import facts
from destroy_records import instance
from destroy_support import site
from resource_fixtures import destroyed, live
from returned_adoption_checks import current, keep
from returned_adoption_support import delete_asked, manual_record, vanished

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site


@pytest.mark.parametrize("make", [instance, manual_record])
def test_a_healthy_recorded_instance_is_refused(
    tmp_path: Path, make: Callable[[Site], object]
) -> None:
    place = site(tmp_path)
    make(place)
    label = str(current(place)[0][1])
    before = facts(place)
    with pytest.raises(StateError, match="already recorded"):
        keep(place, label)
    assert facts(place) == before


def test_a_pending_deletion_of_a_gone_record_is_not_overridden(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    found = instance(place)
    vanished(place, found)
    delete_asked(place, found)
    before = facts(place)
    named = "`destroy-instance vast:9` finishes that deletion and destroys the instance"
    with pytest.raises(StateError, match=named):
        keep(place, found.target.label)
    assert facts(place) == before


def test_a_pending_deletion_of_an_unrecorded_instance_is_not_overridden(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    found = instance(place)
    destroyed(place.bound, live(found))
    delete_asked(place, found)
    before = facts(place)
    with pytest.raises(StateError, match="still pending"):
        keep(place, found.target.label)
    assert facts(place) == before
