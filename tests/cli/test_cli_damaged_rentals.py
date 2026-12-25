#!/usr/bin/env python3
# Check that missing rows are refused plainly, even after the operator agreed.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import damaged, refusal, value
from cli_resource_action_destroy_support import DESTROY, desk
from destroy_answers import EMPTY, LIVE
from destroy_records import instance
from destroy_support import site
from fake_transport import ok
from vast_adoption_support import listing, row, single

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.resource_action_records import adopt_command

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

OPERATION = "SELECT op_id FROM attempt"


def _forgotten(tmp_path: Path) -> Site:
    """Record a never-seen instance and forget it through the real command."""
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    at = desk(place, tmp_path, EMPTY, EMPTY)
    at.replies = ["yes"]
    done = at.invoke(forget_command, "--instance", "vast:9")
    assert done.exit_code == 0, done.stderr
    return place


def test_forget_without_its_rental_saves_nothing(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=True)
    rental = value(place.access.root, OPERATION)
    damaged(place.access.root, "DELETE FROM rental")
    at = desk(place, tmp_path, EMPTY, EMPTY)
    at.replies = ["yes"]
    said = refusal(at, forget_command, "--instance", "vast:9")
    assert f"The saved record of rental {rental} is missing" in said
    assert len(at.prompts) == 1


def test_adopt_without_its_rental_saves_nothing(tmp_path: Path) -> None:
    place = _forgotten(tmp_path)
    root = place.access.root
    rental = value(root, OPERATION)
    label = value(root, "SELECT label FROM attempt")
    damaged(root, "DELETE FROM rental")
    read = [single(9, label), listing([row(9, label)], 1)]
    at = desk(place, tmp_path, *(ok(text) for text in read * 2))
    at.replies = ["yes"]
    said = refusal(at, adopt_command, "--instance", "vast:9")
    assert f"The saved record of rental {rental} is missing" in said
    assert len(at.prompts) == 1


def test_destroy_says_records_do_not_fit_together(tmp_path: Path) -> None:
    place = _forgotten(tmp_path)
    damaged(place.access.root, "DELETE FROM instance_terms")
    at = desk(place, tmp_path, LIVE, LIVE)
    said = refusal(at, DESTROY, "vast:9", "--yes")
    assert "The saved records do not fit together" in said
    assert "this change was not saved" in said
    assert "Check the Vast console for resources that may be billing" in said
    assert "FOREIGN KEY" not in said
