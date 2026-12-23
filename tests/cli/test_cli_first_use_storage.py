#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_first_use_storage.py
"""The first-use question states the storage location and holds to it."""

from typing import TYPE_CHECKING

import pytest
from cli_ancestor_support import search_only
from cli_rent_support import Machine
from cli_storage_support import DECLARES, looked_up, printed

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops import VerifiedAccount


def test_a_verified_location_needs_no_prior_sync_claim(tmp_path: Path) -> None:
    machine = Machine(tmp_path, lambda _: "yes")
    root = tmp_path / "fresh"
    shown = looked_up(root)
    assert not shown.requires_declaration, "the test host has an unreadable parent"
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 0, done.stderr
    assert printed(shown) in done.stderr
    assert DECLARES not in done.stderr


@pytest.mark.parametrize(
    ("answer", "name", "code"),
    [
        (None, "ho\x1bme", 1),
        (lambda _: "no", "ho\x1bme", 1),
        (lambda _: "yes", "home", 0),
    ],
    ids=["no-tty", "no", "yes"],
)
def test_an_unreadable_parent_needs_the_declaration(
    tmp_path: Path, answer: Callable[[str], str] | None, name: str, code: int
) -> None:
    home = tmp_path / "locked" / name
    home.mkdir(parents=True)
    root = home / "fresh"
    machine = Machine(tmp_path, answer)
    with search_only(home.parent):
        shown = looked_up(root)
        done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert (shown.path, shown.requires_declaration) == (home, True)
    assert done.exit_code == code, done.stderr
    assert printed(shown) in done.stderr
    assert DECLARES in done.stderr
    assert "\x1b" not in done.stderr
    assert root.exists() == (code == 0)
    assert machine.creates() == int(code == 0)


@pytest.mark.parametrize(
    "during", ["question", "proof"], ids=["during-question", "during-second-proof"]
)
def test_a_location_which_changes_after_it_was_shown_publishes_nothing(
    tmp_path: Path, during: str
) -> None:
    outer = tmp_path / "outer"
    (outer / "home").mkdir(parents=True)
    root = outer / "home" / "fresh"
    answered: list[str] = []

    def move(now: str) -> None:
        if answered and now == during:
            outer.chmod(0o111)

    def answer(_: str) -> str:
        answered.append("yes")
        move("question")
        return "yes"

    def prove(_: str) -> VerifiedAccount:
        move("proof")
        return machine.rig.bound.account

    machine = Machine(tmp_path, answer, prove=prove)
    try:
        done = machine.run("vast:77", "--yes", state_dir=str(root))
    finally:
        outer.chmod(0o700)
    assert done.exit_code == 1
    assert "storage location changed" in done.stderr
    assert during == "proof" or not root.exists()
    assert not (root / "active").exists()
    assert not (root / "publication.v1").exists()
    assert machine.creates() == 0
