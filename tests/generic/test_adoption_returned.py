#!/usr/bin/env python3
# Check adoption keeps a returned instance deliberately, telling what it was.
"""Real state throughout; the provider listing and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import pinned_instance
from destroy_support import site
from returned_adoption_checks import REMOVED, archived, keep, keep_and_check, rows
from returned_adoption_support import (
    deleted,
    forgotten,
    forgotten_unseen,
    manual_gone,
    release,
    rental_gone,
    vanished,
)

from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.pin_slots import slot_name

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

type Past = Callable[[Site], str]

RELEASED = "had its rental attempt released"
PASTS = [
    (rental_gone, "was recorded as gone"),
    (manual_gone, "was recorded as gone"),
    (deleted, "was recorded as deleted"),
    (forgotten, REMOVED),
    (forgotten_unseen, "was recorded as forgotten"),
    (release, RELEASED),
]
ARCHIVED = [(deleted, REMOVED), (forgotten, REMOVED), (release, RELEASED)]
_ATTEMPTS = "SELECT * FROM attempt ORDER BY attempt_id"


@pytest.mark.parametrize(("past", "phrase"), PASTS)
def test_an_instance_let_go_of_is_kept_after_saying_so(
    tmp_path: Path, past: Past, phrase: str
) -> None:
    place = site(tmp_path)
    label = past(place)
    attempts = rows(place, _ATTEMPTS)
    keep_and_check(place, label, phrase)
    assert rows(place, _ATTEMPTS) == attempts


@pytest.mark.parametrize(("past", "phrase"), ARCHIVED)
def test_an_archived_past_is_told_and_the_instance_kept(
    tmp_path: Path, past: Past, phrase: str
) -> None:
    place = site(tmp_path)
    label = past(place)
    archived(place)
    assert rows(place, "SELECT count(*) FROM attempt") == [(0,)]
    keep_and_check(place, label, phrase)


@pytest.mark.parametrize("past", [rental_gone, manual_gone])
def test_a_gone_record_is_replaced_and_marks_keep_their_outcome(
    tmp_path: Path, past: Past
) -> None:
    place = site(tmp_path)
    label = past(place)
    history = "SELECT 'gone', gone_at FROM attempt WHERE gone_at IS NOT NULL "
    history += "UNION ALL SELECT outcome, changed_at FROM deletion"
    before = rows(place, history)
    assert len(before) == 1
    assert keep(place, label).disposition is Disposition.RETURNED
    assert rows(place, history) == before
    held = "SELECT slot, state FROM pin_slot ORDER BY slot"
    assert rows(place, held) == [(1, "retired"), (2, "active")]


def test_the_earlier_host_key_is_discarded(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = pinned_instance(place)
    hosts = place.bound.root / "active" / "known-hosts"
    assert found.slot is not None
    assert (hosts / slot_name(found.slot)).exists()
    vanished(place, found)
    keep_and_check(place, found.target.label, "was recorded as gone")
    assert not (hosts / slot_name(found.slot)).exists()


def test_a_kept_forgotten_unseen_instance_counts_as_seen(tmp_path: Path) -> None:
    place = site(tmp_path)
    label = forgotten_unseen(place)
    assert rows(place, "SELECT count(*) FROM instance_sighting") == [(0,)]
    keep(place, label)
    assert rows(place, "SELECT count(*) FROM instance_sighting") == [(1,)]
