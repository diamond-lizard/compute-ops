#!/usr/bin/env python3
# Imported by the damaged record tests of a pending delete: build one, then damage it.
"""Real commands and state; only the wire, the owner and ssh are fakes."""

from typing import TYPE_CHECKING

from cli_damaged_sent_wire import CutCleanup
from cli_rent_support import Machine
from cli_resource_action_destroy_support import DESTROY
from cli_resource_action_support import Desk
from destroy_answers import deletes
from destroy_transports import Crashing
from restore_preflight_support import active_database, damage
from test_cli_damaged_identity_pending import PRESENT, Deleting
from vast_rental_wire_support import NEW

if TYPE_CHECKING:
    from pathlib import Path

    from click.testing import Result
    from fake_transport import ScriptedTransport

TARGET = f"vast:{NEW}"
NAME = f"instance {TARGET}"
UNDECODABLE = "CAST(x'ff' AS TEXT)"
PENDING_OPERATION = "WHERE op_id = (SELECT op_id FROM deletion)"


def cleanup_pending(folder: Path) -> Machine:
    """Fail a rental over ssh and cut its cleanup short as the delete leaves."""
    machine = Machine(folder, wire=CutCleanup())
    machine.rig.ssh.up = False
    cut = machine.run("vast:77", "--yes")
    assert isinstance(cut.exception, RuntimeError), (cut.exception, cut.stderr)
    return machine


def unfinished_rental(folder: Path) -> Machine:
    """Die in the ssh check of a created instance, leaving its rental unfinished."""
    machine = Machine(folder, wire=Deleting())

    def die() -> None:
        if machine.creates():
            message = "killed while checking ssh"
            raise RuntimeError(message)

    machine.rig.ssh.during = die
    cut = machine.run("vast:77", "--yes")
    assert isinstance(cut.exception, RuntimeError), (cut.exception, cut.stderr)
    return machine


def destroy_pending(folder: Path) -> Machine:
    """Rent, then cut a deliberate destruction short as the delete leaves."""
    machine = Machine(folder, wire=Deleting())
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    at = _desk(machine, Crashing([PRESENT, PRESENT]))
    cut = at.invoke(DESTROY, TARGET, "--yes")
    assert isinstance(cut.exception, RuntimeError), cut.stderr
    return machine


def _desk(machine: Machine, wire: ScriptedTransport) -> Desk:
    root, proof = machine.rig.access.root, machine.rig.owner.account
    return Desk(machine.folder, root, wire, proof)


def spoil(machine: Machine, sql: str, trigger: str | None = None) -> None:
    """Damage the saved records with one statement."""
    damage(active_database(machine.rig.access.root), sql, trigger=trigger)


def destroy(machine: Machine, wire: ScriptedTransport) -> tuple[Result, int]:
    """Run ``destroy-instance``; return the result and the deletes it sent."""
    before = len(deletes(wire.requests))
    done = _desk(machine, wire).invoke(DESTROY, TARGET, "--yes")
    return done, len(deletes(wire.requests)) - before


def refusal_of(done: Result) -> str:
    """Return the closing error line of a command which failed plainly."""
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert isinstance(done.exception, SystemExit)
    return done.stderr[done.stderr.rindex("Error: ") :]


def damage_said(record: str, sent: str) -> str:
    """Return the whole refusal for one damaged record."""
    return (
        f"Error: The saved record of {record}. {sent} compute-ops could not "
        f"finish this because the record is damaged. The {NAME} may still exist "
        "and be billing. Check it in the Vast console, and destroy it there if "
        "you do not need it.\n"
    )
