#!/usr/bin/env python3
# Check forget over a record which does not fit its host-key slot.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_identity_support import MISFIT, MOVED, RENAMED, swapped
from cli_damaged_records_support import damaged, refusal
from cli_resource_action_destroy_support import desk
from destroy_answers import EMPTY
from destroy_records import instance
from destroy_support import site

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("damage", [RENAMED, MOVED])
def test_forget_finds_the_record_under_its_old_identity(
    tmp_path: Path, damage: str
) -> None:
    place = site(tmp_path / "s")
    instance(place)
    damaged(place.access.root, damage)
    at = desk(place, tmp_path, EMPTY)
    said = refusal(at, forget_command, "--instance", "vast:9")
    assert "records of instance vast:9 do not fit together" in said
    assert "forget --instance vast:9 --force" in said
    assert at.prompts == []


def test_forget_refuses_a_record_holding_another_slot(tmp_path: Path) -> None:
    at = desk(swapped(tmp_path), tmp_path, EMPTY, EMPTY)
    at.replies = ["yes"]
    said = refusal(at, forget_command, "--instance", "vast:9")
    assert "records of instance vast:9" in said
    assert MISFIT in said
    assert "State database operation failed" not in said
