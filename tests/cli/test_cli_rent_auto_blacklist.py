#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_auto_blacklist.py
"""A failed startup lists the machine, and the next rent-instance refuses it."""

import json
from typing import TYPE_CHECKING

from auto_blacklist_support import once_created
from auto_blacklist_text import FAILED_REASON, added_line
from blacklist_support import UNSTAMPED, tampered
from cli_blacklist_support import NOW, unused_actions
from cli_rent_startup_wire import SAID, Broken
from cli_rent_support import Machine
from click.testing import CliRunner

from compute_ops.cli.blacklist import blacklist_command
from compute_ops.cli.blacklist_host import Host

if TYPE_CHECKING:
    from pathlib import Path


def _failing(folder: Path) -> tuple[Machine, Broken]:
    wire = Broken()
    machine = Machine(folder, wire=wire)
    wire.clock, machine.rig.ssh.up = machine.rig.clock, False
    return machine, wire


def test_the_failed_machine_is_listed_and_then_refused(tmp_path: Path) -> None:
    machine, _ = _failing(tmp_path)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, done.stderr
    assert added_line(FAILED_REASON) in done.stderr
    command = blacklist_command(lambda: Host({}, lambda: NOW, unused_actions()))
    config = str(tmp_path / "config.yml")
    listed = CliRunner().invoke(command, ["list", "--config-file", config, "--json"])
    [entry] = json.loads(listed.stdout)["entries"]
    del entry["added_at"]
    assert entry == {
        "provider": "vast",
        "machine_id": 20,
        "added_by": "program",
        "reason": FAILED_REASON,
        "instance_id": "4242",
        "provider_message": f"status loading: {SAID}",
    }
    again = machine.run("vast:77", "--yes")
    assert again.exit_code == 1
    assert "vast machine 20 is blacklisted since" in again.stderr
    assert "About to rent" not in again.stderr
    assert machine.creates() == 1


def test_a_damaged_entry_changes_no_exit_code(tmp_path: Path) -> None:
    machine, wire = _failing(tmp_path)
    root = machine.rig.access.root

    def damage() -> None:
        tampered(root, UNSTAMPED)
        tampered(root, "UPDATE blacklist SET added_by = 'someone'")

    machine.rig.ssh.during = once_created(wire, damage)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, done.stderr
    assert "did not become ready" in done.stderr
    assert "Settled: " in done.stderr
    said = "vast machine 20 could not be confirmed as added to the blacklist: "
    assert said in done.stderr
