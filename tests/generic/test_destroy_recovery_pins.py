#!/usr/bin/env python3
# Check pinned instances are disposed of, and recorded, during a pending recovery.
"""Destroy and forget leave no removing slot that would block the recovery."""

from typing import TYPE_CHECKING

from destroy_answers import DELETED, EMPTY, LIVE
from destroy_ledger import recorded
from destroy_records import pinned_instance
from destroy_recovery_support import destroy_interactively, restore, restored_site
from destroy_support import site
from fake_transport import ScriptedTransport
from forget_support import answered, forget
from pin_support import slot_file, slot_state
from recovery_site_checks import disposals, require_settled_site
from resource_fixtures import absent, live

from compute_ops.core.forget_recorded import STRANDED
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_a_pinned_instance_is_destroyed_and_disposed_under_recovery(
    tmp_path: Path,
) -> None:
    place, _ = restored_site(tmp_path, pinned=True)
    assert slot_file(place.bound.root).exists()
    destroy_interactively(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    assert not slot_file(place.bound.root).exists()
    assert slot_state(place.bound.root) == "retired"
    assert disposals(place) == ["9"]
    require_settled_site(place)


def test_a_vanished_pinned_instance_is_forgotten_and_disposed_under_recovery(
    tmp_path: Path,
) -> None:
    place, _ = restored_site(tmp_path, pinned=True)
    lines = forget(
        place, ResourceKind.INSTANCE, 9, EMPTY, EMPTY, confirmation=answered()
    )
    assert lines
    assert STRANDED not in lines
    assert recorded(place) == ()
    assert not slot_file(place.bound.root).exists()
    assert slot_state(place.bound.root) == "retired"
    assert disposals(place) == ["9"]
    require_settled_site(place)


def test_a_stranded_forget_is_finished_under_recovery(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = pinned_instance(place)
    absent(place.bound, live(found), forget=True)
    assert recorded(place) == ()
    restore(place)
    assert slot_state(place.bound.root) == "removing"
    ask = answered()
    lines = forget(place, ResourceKind.INSTANCE, 9, EMPTY, EMPTY, confirmation=ask)
    assert lines == [STRANDED]
    assert not slot_file(place.bound.root).exists()
    assert slot_state(place.bound.root) == "retired"
    assert disposals(place) == ["9"]
    require_settled_site(place)
