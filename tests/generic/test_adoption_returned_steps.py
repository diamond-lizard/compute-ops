#!/usr/bin/env python3
# Check an interrupted keep, keeping in recovery and a kept instance leaving again.
"""Interrupted states come from the writes adoption itself makes."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import pinned_instance
from destroy_recovery_support import restore
from destroy_support import site
from recovery_execution_support import actions
from resource_fixtures import destroyed, live
from returned_adoption_checks import REMOVED, current, keep, keep_and_check, kept, rows
from returned_adoption_support import (
    IDENTITY,
    delete_asked,
    manual_gone,
    rental_gone,
    vanished,
)
from state_fixtures import committed

from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.removal import remove_record

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.state.resources import Resource


def _record_removed(place: Site, found: Resource) -> None:
    bound = place.bound
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        remove_record(db, live(found))


def _slot_retired(place: Site, found: Resource) -> None:
    _record_removed(place, found)
    with writer(place.bound.root) as owner:
        dispose(owner, place.bound.account, IDENTITY, 40)


@pytest.mark.parametrize("stopped_after", [_record_removed, _slot_retired])
def test_an_interrupted_keep_stays_known_and_a_rerun_finishes_it(
    tmp_path: Path, stopped_after: Callable[[Site, Resource], None]
) -> None:
    place = site(tmp_path)
    found = pinned_instance(place)
    vanished(place, found)
    stopped_after(place, found)
    assert current(place) == []
    assert rows(place, "SELECT instance_id FROM pin_slot") == [("9",)]
    keep_and_check(place, found.target.label, REMOVED)
    states = rows(place, "SELECT state FROM pin_slot ORDER BY slot")
    assert states == [("retired",), ("active",)]


def test_keeping_during_recovery_is_audited_and_leaves_it_pending(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    label = rental_gone(place)
    restore(place)
    done = keep(place, label)
    assert done.disposition is Disposition.RETURNED
    assert done.recovery_pending
    assert actions(place.bound.root) == ["adopt", "dispose", "adopt"]
    assert current(place) == kept(label)


def test_a_kept_instance_destroyed_again_is_past_evidence_again(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    label = rental_gone(place)
    saved = keep(place, label).resource
    destroyed(place.bound, live(saved), 50)
    assert current(place) == []
    assert rows(place, "SELECT count(*) FROM pin_slot") == [(2,)]
    keep_and_check(place, label, "was recorded as deleted")


def test_a_kept_instance_vanishing_again_is_recorded_as_gone_again(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    label = manual_gone(place)
    saved = keep(place, label).resource
    delete_asked(place, saved)
    vanished(place, saved)
    assert current(place) == [("manual", label, None, 1)]
    assert keep(place, label).disposition is Disposition.RETURNED
    assert current(place) == kept(label)
