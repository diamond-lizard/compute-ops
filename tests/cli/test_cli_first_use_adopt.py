#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_first_use_adopt.py
"""Adoption into an empty state directory asks about storage, then the resource."""

from typing import TYPE_CHECKING

from cli_resource_action_support import Desk
from destroy_support import site
from fake_transport import ScriptedTransport, ok
from vast_adoption_support import later_page

from compute_ops.cli.resource_action_records import adopt_command

if TYPE_CHECKING:
    from pathlib import Path


def test_a_first_adoption_creates_state_then_records(tmp_path: Path) -> None:
    proof = site(tmp_path / "site").bound.account
    wire = ScriptedTransport([ok(text) for text in later_page() * 2])
    root = tmp_path / "fresh"
    at = Desk(tmp_path, root, wire, proof, ["yes", "yes"])
    done = at.invoke(adopt_command, "--instance", "vast:9")
    assert done.exit_code == 0, done.stderr
    assert "No records were found" in done.stderr
    assert "Recorded instance vast:9 (manual)." in done.stdout
    assert len(at.prompts) == 2


def test_a_declined_first_adoption_creates_nothing(tmp_path: Path) -> None:
    proof = site(tmp_path / "site").bound.account
    root = tmp_path / "fresh"
    at = Desk(tmp_path, root, ScriptedTransport([]), proof, ["no"])
    done = at.invoke(adopt_command, "--instance", "vast:9")
    assert done.exit_code == 1
    assert "nothing was created" in done.stderr
    assert not root.exists()
