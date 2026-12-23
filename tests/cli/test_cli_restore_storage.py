#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_restore_storage.py
"""The restoration question states the storage location and holds to it."""

from typing import TYPE_CHECKING

import pytest
from cli_ancestor_support import search_only
from cli_restore_support import Machine, plain_backup
from cli_storage_support import DECLARES, looked_up, printed
from state_support import ACCOUNT

if TYPE_CHECKING:
    from pathlib import Path


def test_a_verified_location_needs_no_prior_sync_claim(tmp_path: Path) -> None:
    machine = Machine(tmp_path, proof=ACCOUNT)
    backup = plain_backup(tmp_path)
    shown = looked_up(machine.root)
    assert not shown.requires_declaration, "the test host has an unreadable parent"
    result = machine.run("--from", str(backup))
    assert (result.exit_code, machine.asked) == (5, 1), result.stderr
    assert printed(shown) in result.stderr
    assert DECLARES not in result.stderr


@pytest.mark.parametrize(
    ("reply", "terminal", "reason"),
    [("no", True, "declined"), ("yes", False, "not a terminal")],
)
def test_without_the_declaration_nothing_is_installed(
    tmp_path: Path, *, reply: str, terminal: bool, reason: str
) -> None:
    home = tmp_path / "locked" / "home"
    home.mkdir(parents=True)
    backup = plain_backup(tmp_path)
    machine = Machine(home, proof=ACCOUNT, reply=reply, terminal=terminal)
    with search_only(home.parent):
        shown = looked_up(machine.root)
        result = machine.run("--from", str(backup))
    assert (shown.path, shown.requires_declaration) == (home, True)
    assert (result.exit_code, result.stdout) == (1, "")
    assert reason in result.stderr
    assert printed(shown) in result.stderr
    assert DECLARES in result.stderr
    assert not machine.root.exists()


class _Moving(Machine):
    """Take read access from above the state area while being asked."""

    def answer(self, prompt: str) -> str:
        """Change where the search stops, then give the scripted reply."""
        self.folder.parent.chmod(0o111)
        return super().answer(prompt)


def test_a_location_which_changes_during_the_question_installs_nothing(
    tmp_path: Path,
) -> None:
    home = tmp_path / "outer" / "home"
    home.mkdir(parents=True)
    backup = plain_backup(tmp_path)
    machine = _Moving(home, proof=ACCOUNT)
    try:
        result = machine.run("--from", str(backup))
    finally:
        home.parent.chmod(0o700)
    assert (result.exit_code, machine.asked) == (1, 1), result.stderr
    assert "storage location changed" in result.stderr
    assert not machine.root.exists()
