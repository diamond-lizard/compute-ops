#!/usr/bin/env python3
# Check destroy-instance refuses a record which does not fit its host-key slot.
"""Real commands and damaged rows; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_identity_support import MISFIT, MOVED, RENAMED, said_of, swapped
from cli_damaged_records_support import damaged, refusal, tables
from cli_resource_action_destroy_support import DESTROY, desk, sent
from destroy_answers import LIVE
from destroy_records import instance
from destroy_support import site

if TYPE_CHECKING:
    from pathlib import Path

CONSOLE = "Check it in the Vast console, and destroy it there"


def _advises_no_command(said: str) -> None:
    assert said_of("9") in said
    assert MISFIT in said
    assert CONSOLE in said
    assert "`" not in said
    assert "destroy-instance" not in said
    assert "forget" not in said


@pytest.mark.parametrize("unseen", [False, True])
@pytest.mark.parametrize("damage", [RENAMED, MOVED])
def test_destroy_instance_refuses_before_asking(
    tmp_path: Path, damage: str, *, unseen: bool
) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=unseen)
    damaged(place.access.root, damage)
    at = desk(place, tmp_path)
    at.replies = ["yes"]
    _advises_no_command(refusal(at, DESTROY, "vast:9"))
    assert at.prompts == []


def test_destroy_instance_refuses_damage_made_while_asked(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place)
    root = place.access.root
    at = desk(place, tmp_path, LIVE, LIVE)
    at.replies = ["yes"]
    left: dict[str, list[str]] = {}

    def during() -> None:
        damaged(root, RENAMED)
        left.update(tables(root))

    at.during = during
    done = at.invoke(DESTROY, "vast:9")
    assert done.exit_code == 1, (done.stderr, done.exception)
    _advises_no_command(done.stderr)
    assert len(at.prompts) == 1
    assert sent(at) == []
    assert tables(root) == left


def test_destroy_refuses_a_record_holding_another_slot(tmp_path: Path) -> None:
    at = desk(swapped(tmp_path), tmp_path)
    at.replies = ["yes"]
    _advises_no_command(refusal(at, DESTROY, "vast:9"))
    assert at.prompts == []
