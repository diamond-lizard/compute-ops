#!/usr/bin/env python3
# Check what a forced forget ends, and what a stuck or busy step leaves.
"""Real commands and state; only the wire and the operator are scripted."""

import fcntl
from typing import TYPE_CHECKING

from cli_damaged_records_support import refusal, value
from cli_forced_forget_damage import wrong_attempt, wrong_record
from cli_forced_forget_rentals import failed_rental
from cli_forced_forget_support import force, left, operator, recorded_instance
from cli_resource_action_destroy_support import DESTROY
from cli_resource_action_support import Desk
from destroy_transports import Crashing
from fake_transport import ok
from resource_fixtures import absent, adopted, live

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_a_failed_rentals_cleanup_ends(tmp_path: Path) -> None:
    place, _ = failed_rental(tmp_path)
    assert left(place.access.root)["rentals"] == [("required",)]
    done = force(operator(place, tmp_path))
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "ends the automatic cleanup of its rental" in done.stderr
    assert "automatic cleanup of its rental, now ended" in done.stdout
    assert left(place.access.root)["rentals"] == [("settled",)]


def test_a_busy_cleanup_lock_changes_nothing(tmp_path: Path) -> None:
    place, op_id = failed_rental(tmp_path)
    lock = place.access.root / "active" / "operations" / f"{op_id}.lock"
    at = operator(place, tmp_path)
    with lock.open("rb") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        said = refusal(at, forget_command, "--instance", "vast:9", "--force")
    assert "Operation lock is busy" in said
    assert "--force" not in said


def test_a_stuck_removal_of_another_id_does_not_block_the_target(
    tmp_path: Path,
) -> None:
    place = recorded_instance(tmp_path)
    other = adopted(place.bound, "12", ResourceKind.INSTANCE)
    absent(place.bound, live(other), forget=True)
    (place.access.root / "active" / "known-hosts" / f"{2:016x}").mkdir()
    done = force(operator(place, tmp_path))
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert left(place.access.root)["keys"] == [("9", "retired"), ("12", "removing")]


def test_a_deletion_of_an_id_only_the_key_names_stays(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    answers = ok('{"instances": {"id": 9}}')
    wire = Crashing([answers, answers])
    cut = Desk(tmp_path, place.access.root, wire, place.bound.account).invoke(
        DESTROY, "vast:9", "--yes"
    )
    assert isinstance(cut.exception, RuntimeError), cut.stderr
    wrong_record(place.access.root, "7")
    wrong_attempt(place.access.root, "7")
    done = force(operator(place, tmp_path))
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "open deletion" not in done.stderr + done.stdout
    assert value(place.access.root, "SELECT outcome FROM deletion") == "pending"
