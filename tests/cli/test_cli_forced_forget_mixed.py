#!/usr/bin/env python3
# Check forced forgetting where two instances' records are mixed or one has no attempt.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_damaged_identity_support import swapped
from cli_damaged_records_support import refusal
from cli_forced_forget_damage import wrong_record
from cli_forced_forget_support import force, left, operator
from destroy_support import site
from resource_fixtures import adopted

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_forcing_one_of_two_swapped_leaves_the_other(tmp_path: Path) -> None:
    place = swapped(tmp_path)
    at = operator(place, tmp_path)
    said = refusal(at, forget_command, "--instance", "vast:9")
    assert "Another instance's records are mixed in" in said
    first = force(at, "9")
    assert first.exit_code == 0, (first.stderr, first.exception)
    assert "The other instance's records are kept" in first.stderr
    assert "host-key record of" not in first.stdout
    assert left(place.access.root)["records"] == [("instance", "12")]
    assert left(place.access.root)["keys"] == [("9", "active"), ("12", "active")]
    second = force(operator(place, tmp_path), "12")
    assert second.exit_code == 0, (second.stderr, second.exception)
    assert left(place.access.root)["keys"] == [("9", "retired"), ("12", "retired")]


def test_an_adopted_instance_without_attempt(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    wrong_record(place.access.root, "13")
    said = refusal(operator(place, tmp_path), forget_command, "--instance", "vast:12")
    assert "instance record vast:13" in said
    assert "rental attempt" not in said
    done = force(operator(place, tmp_path), "12")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert left(place.access.root)["records"] == []
    assert left(place.access.root)["keys"] == [("12", "retired")]
