#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_linked_state_race.py
"""A link changed while the rental asks publishes at neither place."""

from typing import TYPE_CHECKING

import pytest
from cli_rent_support import Machine
from link_support import retargeting, two_places

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops import VerifiedAccount


@pytest.mark.parametrize("target", ["second", "gone"], ids=["moved", "broken"])
@pytest.mark.parametrize("during", ["question", "proof"])
def test_a_rental_refuses_a_link_changed_after_it_was_shown(
    tmp_path: Path, during: str, target: str
) -> None:
    first, second, link = two_places(tmp_path)
    move = retargeting(link, tmp_path / target)
    answered: list[str] = []

    def answer(_: str) -> str:
        answered.append("yes")
        if during == "question":
            move()
        return "yes"

    def prove(_: str) -> VerifiedAccount:
        if answered and during == "proof":
            move()
        return machine.rig.bound.account

    machine = Machine(tmp_path, answer, prove=prove)
    done = machine.run("vast:77", "--yes", state_dir=str(link))
    assert done.exit_code == 1
    assert "storage location changed" in done.stderr
    assert not (first / "active").exists()
    assert not (first / "publication.v1").exists()
    assert during == "proof" or list(first.iterdir()) == []
    assert list(second.iterdir()) == []
    assert not (tmp_path / "gone").exists()
    assert machine.creates() == 0
