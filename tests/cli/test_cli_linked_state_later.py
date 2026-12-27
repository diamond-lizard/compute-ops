#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_linked_state_later.py
"""A link moved between or during commands does not quietly start new records."""

from typing import TYPE_CHECKING

from cli_rent_support import Machine
from cli_resource_action_support import Desk
from destroy_support import site
from fake_transport import ScriptedTransport
from link_support import linked, retargeting, two_places
from report_support import tree_state

from compute_ops.cli.resource_action_records import adopt_command

if TYPE_CHECKING:
    from pathlib import Path


def test_a_moved_link_asks_again_and_a_no_changes_nothing(tmp_path: Path) -> None:
    machine = Machine(tmp_path, lambda _: "no")
    records = machine.rig.access.root
    empty = tmp_path / "empty"
    empty.mkdir(mode=0o700)
    link = linked(tmp_path / "link", records)
    retargeting(link, empty)()
    before = tree_state(records)
    done = machine.run("vast:77", "--yes", state_dir=str(link))
    assert done.exit_code == 1, done.stderr
    assert f"No records were found in the state directory:\n  {empty}\n" in done.stderr
    assert f"through a symbolic link:\n  {link}\n" in done.stderr
    assert "IF YOU HAVE RENTED OR ADOPTED ANYTHING" in done.stderr
    assert "declined; nothing was created" in done.stderr
    assert list(empty.iterdir()) == []
    assert tree_state(records) == before
    assert machine.creates() == 0


def test_an_adoption_refuses_a_link_changed_during_the_question(tmp_path: Path) -> None:
    proof = site(tmp_path / "site").bound.account
    first, second, link = two_places(tmp_path)
    at = Desk(tmp_path, link, ScriptedTransport([]), proof, ["yes"])
    at.during = retargeting(link, second)
    done = at.invoke(adopt_command, "--instance", "vast:9")
    assert done.exit_code == 1, done.stderr
    assert "storage location changed" in done.stderr
    assert list(first.iterdir()) == list(second.iterdir()) == []
