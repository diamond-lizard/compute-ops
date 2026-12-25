#!/usr/bin/env python3
# Check adoption refuses damaged identities before its first commit.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_damaged_identity_support import (
    MOVED,
    RENAMED,
    label_of,
    said_of,
    swap_slots,
)
from cli_damaged_records_support import damaged, refusal
from cli_resource_action_destroy_support import desk
from destroy_records import fresh_rental, instance
from destroy_support import site
from fake_transport import ok
from resource_fixtures import adopted
from returned_adoption_support import vanished
from vast_adoption_support import listing, row, single

from compute_ops.cli.resource_action_records import adopt_command
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from cli_resource_action_support import Desk
    from destroy_support import Site


def _listed(place: Site, folder: Path, native: int) -> Desk:
    """Return an operator whose account lists ``native`` under the rental's label."""
    label = label_of(place)
    read = [single(native, label), listing([row(native, label)], 1)]
    at = desk(place, folder, *(ok(text) for text in read * 2))
    at.replies = ["yes"]
    return at


def test_adopt_of_a_renamed_record_is_a_conflict(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place)
    damaged(place.access.root, RENAMED)
    at = _listed(place, tmp_path, 9)
    said = refusal(at, adopt_command, "--instance", "vast:9")
    assert "contradicts this target" in said
    assert at.prompts == []


def test_adopt_of_a_moved_record_saves_nothing(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place)
    damaged(place.access.root, MOVED)
    at = _listed(place, tmp_path, 9)
    said = refusal(at, adopt_command, "--instance", "vast:9")
    assert said_of("9") in said
    assert "nothing was changed" in said


def test_adopt_checks_a_replaced_record_before_ending_cleanup(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    _, machine = fresh_rental(place)
    vanished(place, machine)
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    swap_slots(place.access.root, "9", "12")
    at = _listed(place, tmp_path, 10)
    said = refusal(at, adopt_command, "--instance", "vast:10")
    assert said_of("9") in said
    assert "nothing was changed" in said
    assert "adopt again" not in said
    assert len(at.prompts) == 1
