#!/usr/bin/env python3
# Check a forget finishes a pin removal an interruption left behind.
"""A gone record with a removing slot is discarded, not refused as unrecorded."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import EMPTY
from destroy_ledger import recorded
from destroy_records import pinned_instance
from destroy_support import site
from forget_support import forget
from pin_support import slot_file
from resource_fixtures import absent, live

from compute_ops.core.forget_recorded import STRANDED
from compute_ops.core.forgetting import NothingRecordedError
from compute_ops.core.state.local_inventory import SlotState
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_a_forget_cut_short_after_its_record_went_is_finished(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = pinned_instance(place)
    absent(place.bound, live(found), forget=True)
    assert recorded(place) == ()
    (before,) = observe(place.bound.root).inventory.slots
    assert before.state is SlotState.REMOVING
    assert forget(place, ResourceKind.INSTANCE, 9, EMPTY, EMPTY) == [STRANDED]
    (after,) = observe(place.bound.root).inventory.slots
    assert after.state is SlotState.RETIRED
    assert not slot_file(place.bound.root).exists()


def test_a_finished_forget_leaves_nothing_to_forget_again(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = pinned_instance(place)
    absent(place.bound, live(found), forget=True)
    forget(place, ResourceKind.INSTANCE, 9, EMPTY, EMPTY)
    with pytest.raises(NothingRecordedError):
        forget(place, ResourceKind.INSTANCE, 9, EMPTY)
