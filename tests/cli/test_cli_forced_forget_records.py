#!/usr/bin/env python3
# Check forced forgetting over a record with a lost row or a changed provider.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged
from cli_forced_forget_support import force, left, operator, recorded_instance
from destroy_answers import EMPTY
from fake_transport import ok
from resource_fixtures import adopted
from restore_preflight_support import active_database, damage
from state_fixtures import viewed
from vast_adoption_support import listing

from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

GUARD = "SELECT sql FROM sqlite_schema WHERE name = 'prevent_live_retirement'"


def test_a_record_whose_provider_changed_is_discarded(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    damaged(place.access.root, "UPDATE resource SET provider = 'other'")
    done = force(operator(place, tmp_path))
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "instance record other:9" in done.stdout
    assert left(place.access.root)["records"] == []
    assert left(place.access.root)["keys"] == [("9", "retired")]


def test_a_missing_rental_attempt_does_not_stop_it(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    damaged(place.access.root, "DELETE FROM attempt")
    done = force(operator(place, tmp_path))
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "rental attempt missing" in done.stderr
    assert "stay on record" not in done.stderr
    assert left(place.access.root)["records"] == []
    assert left(place.access.root)["keys"] == [("9", "retired")]


def test_a_missing_host_key_row_does_not_stop_it(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    database = active_database(place.access.root)
    damage(database, "DELETE FROM pin_slot", trigger="retain_slot")
    done = force(operator(place, tmp_path))
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "host-key record missing" in done.stderr
    assert left(place.access.root)["records"] == []


@pytest.mark.parametrize("state", ["removing", "retired"])
def test_a_key_slot_already_removing_or_retired(tmp_path: Path, state: str) -> None:
    place = recorded_instance(tmp_path)
    database = active_database(place.access.root)
    with viewed(place.access.root) as db:
        guard = str(db.execute(GUARD).fetchone()[0])
    damage(database, "DROP TRIGGER prevent_live_retirement")
    sql = "UPDATE pin_slot SET state = ?"
    damage(database, sql, state, trigger="preserve_slot")
    damage(database, guard)
    done = force(operator(place, tmp_path))
    assert done.exit_code == 0, (done.stderr, done.exception)
    removed = "host-key record of vast:9 (its removal was interrupted)"
    assert (removed in done.stdout) is (state == "removing")
    assert left(place.access.root)["records"] == []
    assert left(place.access.root)["keys"] == [("9", "retired")]


def test_a_revision_moved_by_something_else_still_succeeds(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    at = operator(place, tmp_path)
    at.during = lambda: adopted(place.bound, "12", ResourceKind.INSTANCE)
    done = force(at)
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert left(place.access.root)["records"] == [("instance", "12")]


def test_a_label_which_is_not_text_is_no_label(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    odd = ok(listing([{"id": 9, "label": ["x"]}], 1))
    done = force(operator(place, tmp_path, odd, EMPTY))
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "Vast lists vast:9." in done.stderr
