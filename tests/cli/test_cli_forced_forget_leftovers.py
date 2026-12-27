#!/usr/bin/env python3
# Check what a forced forget does with volumes, deletions and interrupted removals.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import value
from cli_forced_forget_damage import wrong_record
from cli_forced_forget_support import force, left, operator, recorded_instance
from cli_resource_action_destroy_support import DESTROY
from cli_resource_action_support import Desk
from destroy_records import fresh_rental
from destroy_support import site
from destroy_transports import Crashing
from fake_transport import ok
from resource_fixtures import absent, adopted, live

from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_the_rentals_new_volume_is_kept_and_named(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place)
    wrong_record(place.access.root)
    done = force(operator(place, tmp_path))
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "destroy-volume vast:11" in done.stdout
    assert left(place.access.root)["records"] == [("volume", "11")]
    policy = "SELECT volume_cleanup FROM rental"
    assert value(place.access.root, policy) == "settled"


def test_a_pending_deletion_is_closed_as_forgotten(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    live = ok('{"instances": {"id": 9}}')
    cut = Desk(
        tmp_path, place.access.root, Crashing([live, live]), place.bound.account
    ).invoke(DESTROY, "vast:9", "--yes")
    assert isinstance(cut.exception, RuntimeError), cut.stderr
    wrong_record(place.access.root)
    done = force(operator(place, tmp_path))
    assert done.exit_code == 0, (done.stderr, done.exception)
    sent = "a delete already sent may still take effect"
    assert f"closes the open deletion of instance vast:9; {sent}" in done.stderr
    assert f"open deletion of instance vast:9, now closed; {sent}" in done.stdout
    outcome = "SELECT outcome FROM deletion"
    assert value(place.access.root, outcome) == "forgotten"


def test_an_interrupted_removal_is_finished_by_the_same_command(
    tmp_path: Path,
) -> None:
    place = recorded_instance(tmp_path)
    wrong_record(place.access.root)
    blocked = place.access.root / "active" / "known-hosts" / f"{1:016x}"
    blocked.mkdir()
    first = force(operator(place, tmp_path))
    assert first.exit_code == 1, (first.stderr, first.exception)
    assert left(place.access.root)["keys"] == [("9", "removing")]
    blocked.rmdir()
    second = force(operator(place, tmp_path))
    assert second.exit_code == 0, (second.stderr, second.exception)
    assert "its removal was interrupted" in second.stdout
    assert "interrupted host-key removal is left to finish" in second.stderr
    assert left(place.access.root)["keys"] == [("9", "retired")]


def test_an_id_without_a_record_is_not_reported_as_forgotten(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    other = adopted(place.bound, "12", ResourceKind.INSTANCE)
    absent(place.bound, live(other), forget=True)
    done = force(operator(place, tmp_path), "42")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "No record of instance vast:42 was found." in done.stdout
    assert "Forgot what was recorded" not in done.stdout
    assert "host-key record of vast:12" in done.stdout
    assert left(place.access.root)["records"] == [("instance", "9")]
