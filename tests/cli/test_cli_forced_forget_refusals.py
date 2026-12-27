#!/usr/bin/env python3
# Check each forget refusal names --force only where it would get past it.
"""Real commands and state; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged, refusal
from cli_forced_forget_support import (
    UNREADABLE,
    label,
    listed,
    operator,
    recorded_instance,
)
from destroy_records import instance
from destroy_support import site
from returned_adoption_support import vanished

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path

FORCE = "forget --instance vast:9 --force"
DESTROY = "'compute-ops destroy-instance vast:9'"
ADOPT = "adopt --instance vast:9"
TERMS = "UPDATE instance_terms SET hourly_rate = 'x'"


@pytest.mark.parametrize("unseen", [False, True])
def test_a_listed_instance_is_to_be_destroyed_first(
    tmp_path: Path, *, unseen: bool
) -> None:
    place = recorded_instance(tmp_path, unseen=unseen)
    at = operator(place, tmp_path, listed(9, label(place)))
    said = refusal(at, forget_command, "--instance", "vast:9")
    assert said.index(DESTROY) < said.index(FORCE)
    assert ADOPT not in said
    assert "although it keeps billing" in said


def test_a_listed_id_without_a_record_names_no_force(tmp_path: Path) -> None:
    at = operator(site(tmp_path / "s"), tmp_path, listed(9, "x"))
    said = refusal(at, forget_command, "--instance", "vast:9")
    assert "still lists instance vast:9" in said
    assert "--force" not in said


def test_adopt_is_offered_for_a_record_marked_gone(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    vanished(place, instance(place))
    at = operator(place, tmp_path, listed(9, label(place)))
    said = refusal(at, forget_command, "--instance", "vast:9")
    assert ADOPT in said


@pytest.mark.parametrize("recorded", [True, False])
def test_an_unreadable_listing_says_to_try_again(
    tmp_path: Path, *, recorded: bool
) -> None:
    place = recorded_instance(tmp_path) if recorded else site(tmp_path / "s")
    at = operator(place, tmp_path, UNREADABLE)
    said = refusal(at, forget_command, "--instance", "vast:9")
    assert "could not establish whether instance vast:9" in said
    assert ("Try again later" in said) is recorded
    assert (FORCE in said) is recorded


def test_unreadable_terms_are_not_offered_to_force(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    damaged(place.access.root, TERMS)
    at = operator(place, tmp_path, listed(9, "x"))
    assert "--force" not in refusal(at, forget_command, "--instance", "vast:9")
    forced = refusal(
        operator(place, tmp_path), forget_command, "--instance", "vast:9", "--force"
    )
    assert "cannot be read" in forced
    assert "--force" not in forced
