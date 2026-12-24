#!/usr/bin/env python3
# Check a removing slot is finished in a first run, and the destroy in a second.
"""The disposal moves the recovery stamp, so the answer must be given again."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, LIVE, deletes
from destroy_records import pinned_instance
from destroy_recovery_support import destroy_interactively, restore
from destroy_support import site
from fake_transport import ScriptedTransport
from recovery_site_checks import disposals
from resource_fixtures import destroyed, live

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_a_removing_slot_needs_a_second_run_under_recovery(tmp_path: Path) -> None:
    place = site(tmp_path)
    destroyed(place.bound, live(pinned_instance(place)))
    restore(place)
    first = ScriptedTransport([LIVE])
    with pytest.raises(StateError, match="run the command again"):
        destroy_interactively(place, first)
    assert deletes(first.requests) == []
    assert disposals(place) == ["9"]
    second = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_interactively(place, second)
    assert deletes(second.requests) == ["/api/v0/instances/9/"]
