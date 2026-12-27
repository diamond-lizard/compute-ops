#!/usr/bin/env python3
# Check a rent offers only forced forgetting where saved records disagree.
"""Real commands and state; only the wire, the owner and ssh are fakes."""

from typing import TYPE_CHECKING

from cli_damaged_identity_support import RENAMED
from cli_damaged_records_support import damaged
from cli_rent_support import Machine

if TYPE_CHECKING:
    from pathlib import Path

    from click.testing import Result

UNFIT = "Its saved records do not fit together, so compute-ops can neither"
CONSOLE = "Destroy it in the Vast console if it is not needed."
COMMANDS = ("destroy-instance vast:4242",)
FORCE = "'compute-ops forget --instance vast:4242 --force'"


def _rented(folder: Path) -> Machine:
    machine = Machine(folder)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    return machine


def _refused(machine: Machine) -> Result:
    damaged(machine.rig.access.root, RENAMED.replace("'8'", "'1'"))
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert machine.creates() == 1
    assert CONSOLE in done.stderr
    assert FORCE in done.stderr
    for command in (*COMMANDS, "adopt --instance vast:4242"):
        assert command not in done.stderr
    return done


def test_a_listed_instance_gets_console_advice(tmp_path: Path) -> None:
    done = _refused(_rented(tmp_path))
    assert "Instance vast:4242" in done.stderr
    assert "is listed. It may be billing" in done.stderr
    assert f"{UNFIT} destroy nor keep it." in done.stderr
    assert "recorded it as forgotten" not in done.stderr


def test_a_never_seen_instance_gets_console_advice(tmp_path: Path) -> None:
    machine = _rented(tmp_path)
    damaged(machine.rig.access.root, "DELETE FROM instance_sighting")
    machine.wire.record = None
    done = _refused(machine)
    assert "The provider has never shown instance vast:4242" in done.stderr
    assert f"{UNFIT} destroy nor keep it." in done.stderr
