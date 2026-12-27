#!/usr/bin/env python3
# Check what rentals do after contradicting records were forcibly discarded.
"""Real commands and state; only the wire, the owner and ssh are fakes."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged, value
from cli_forced_forget_damage import wrong_attempt, wrong_key
from cli_forced_forget_support import force, listed
from cli_rent_support import Machine
from cli_resource_action_support import Desk
from destroy_answers import EMPTY
from fake_transport import ScriptedTransport, ok
from vast_adoption_support import listing, row, single

from compute_ops.cli.resource_action_records import adopt_command

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from fake_transport import Answer

LABEL = "SELECT label FROM attempt"


def _rented(folder: Path) -> Machine:
    machine = Machine(folder)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    return machine


def _operator(machine: Machine, *answers: Answer) -> Desk:
    root, proof = machine.rig.access.root, machine.rig.owner.account
    wire = ScriptedTransport(list(answers))
    return Desk(machine.folder, root, wire, proof, ["yes"])


@pytest.mark.parametrize("breaker", [wrong_key, wrong_attempt])
def test_a_listed_one_stops_the_next_rental_until_adopted(
    tmp_path: Path, breaker: Callable[[Path], None]
) -> None:
    machine = _rented(tmp_path)
    root = machine.rig.access.root
    breaker(root)
    name = value(root, LABEL)
    shown = listed(4242, name)
    done = force(_operator(machine, shown, shown), "4242")
    assert done.exit_code == 0, (done.stderr, done.exception)
    refused = machine.run("vast:77", "--yes")
    assert refused.exit_code == 1, (refused.stderr, refused.exception)
    assert "Instance vast:4242" in refused.stderr
    assert "adopt --instance vast:4242" in refused.stderr
    assert machine.creates() == 1
    read = [ok(single(4242, name)), ok(listing([row(4242, name)], 1))]
    kept = _operator(machine, *read * 2).invoke(
        adopt_command, "--instance", "vast:4242"
    )
    assert kept.exit_code == 0, (kept.stderr, kept.exception)


def test_a_never_shown_one_no_longer_blocks_rentals(tmp_path: Path) -> None:
    machine = _rented(tmp_path)
    root = machine.rig.access.root
    damaged(root, "DELETE FROM instance_sighting")
    wrong_attempt(root)
    machine.wire.record = None
    blocked = machine.run("vast:77", "--yes")
    assert blocked.exit_code == 1, (blocked.stderr, blocked.exception)
    assert "forget --instance vast:8 --force" in blocked.stderr
    done = force(_operator(machine, EMPTY, EMPTY), "8")
    assert done.exit_code == 0, (done.stderr, done.exception)
    rented = machine.run("vast:77", "--yes")
    assert rented.exit_code == 0, (rented.stderr, rented.exception)
    assert machine.creates() == 2
