#!/usr/bin/env python3
# Check forced forgetting where a rental attempt names another record's instance.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import damaged, refusal
from cli_forced_forget_damage import wrong_attempt
from cli_forced_forget_rentals import two_rentals
from cli_forced_forget_support import force, left, operator, recorded_instance
from resource_fixtures import adopted

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

SWAP = (
    "UPDATE attempt SET candidate_id = NULL, "
    "result_id = CASE result_id WHEN '9' THEN '12' ELSE '9' END"
)


def test_swapped_attempts_are_forced_one_after_the_other(tmp_path: Path) -> None:
    place = two_rentals(tmp_path)
    damaged(place.access.root, SWAP)
    assert sorted(left(place.access.root)["rentals"]) == [("eligible",), ("required",)]
    said = refusal(operator(place, tmp_path), forget_command, "--instance", "vast:9")
    assert "instance record vast:9" in said
    assert "forget --instance vast:9 --force" in said
    first = force(operator(place, tmp_path), "9")
    assert first.exit_code == 0, (first.stderr, first.exception)
    assert "may be the other instance's." in first.stderr
    assert "ends the automatic cleanup of its rental" in first.stderr
    assert sorted(left(place.access.root)["rentals"]) == [("eligible",), ("settled",)]
    assert left(place.access.root)["records"] == [("instance", "12")]
    assert left(place.access.root)["keys"] == [("9", "active"), ("12", "active")]
    assert sorted(left(place.access.root)["attempts"]) == [
        ("12", 0, "confirmed"),
        ("9", 0, "confirmed"),
    ]
    second = force(operator(place, tmp_path), "12")
    assert second.exit_code == 0, (second.stderr, second.exception)
    assert "may be the other instance's" not in second.stderr
    assert left(place.access.root)["rentals"] == [("settled",), ("settled",)]
    assert left(place.access.root)["records"] == []
    assert left(place.access.root)["keys"] == [("9", "retired"), ("12", "retired")]
    assert sorted(left(place.access.root)["attempts"]) == [
        ("12", 0, "confirmed"),
        ("9", 1, "confirmed"),
    ]


def test_an_id_naming_a_healthy_record_and_a_damaged_one_is_refused(
    tmp_path: Path,
) -> None:
    place = recorded_instance(tmp_path)
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    wrong_attempt(place.access.root, "12")
    for arguments in ((), ("--force",)):
        at = operator(place, tmp_path)
        said = refusal(at, forget_command, "--instance", "vast:12", *arguments)
        assert "More than one instance's records name vast:12" in said
        assert "name one of these IDs instead: vast:9" in said
        assert "--force" not in said
        assert at.prompts == []
    done = force(operator(place, tmp_path), "9")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert "may be the other instance's" in done.stderr
    assert left(place.access.root)["records"] == [("instance", "12")]
    assert left(place.access.root)["attempts"] == [("12", 0, "confirmed")]
    assert left(place.access.root)["rentals"] == [("settled",)]
