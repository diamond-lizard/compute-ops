#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_damaged_instance_rent.py
"""A damaged instance price refuses renting until the instance is dealt with."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from cli_damaged_records_support import damaged, tables
from cli_rent_support import Machine
from cli_resource_action_destroy_support import DESTROY
from cli_resource_action_support import Desk
from damaged_price_support import bought
from damaged_rate_support import ALL, HOURLY, INBOUND, rented, saved_rates
from destroy_answers import DELETED, EMPTY, LIVE
from fake_transport import ScriptedTransport
from test_cli_rent_admission import MOUNT, attaching

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import Answer

REUSE = ("--volume", "vast:9", *MOUNT)


def _searches(machine: Machine) -> int:
    """Count the offer searches, of instances and of volumes."""
    posts = machine.wire.sent("POST")
    return sum(urlsplit(item.url).path.endswith("/search/") for item in posts) + sum(
        urlsplit(item.url).path == "/api/v0/bundles/" for item in posts
    )


@pytest.mark.parametrize("sql", [HOURLY, INBOUND, ALL])
@pytest.mark.parametrize("volume", [False, True], ids=["plain", "volume"])
def test_renting_is_refused_before_any_search(
    tmp_path: Path, sql: str, *, volume: bool
) -> None:
    machine = Machine(tmp_path)
    if volume:
        attaching(machine)
        bought(machine.rig.bound)
    else:
        rented(machine.rig.bound)
    root = machine.rig.access.root
    damaged(root, sql)
    name = "vast:8" if volume else "vast:9"
    before = tables(root)
    done = machine.run("vast:77", *(REUSE if volume else ()), "--yes")
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert isinstance(done.exception, SystemExit)
    assert (
        f"A saved price of instance {name} is damaged, so nothing new is rented. "
        f"If you no longer need it, destroy it with 'compute-ops destroy-instance "
        f"{name}'. Once Vast no longer lists it, 'compute-ops forget --instance "
        f"{name}' drops its record. Resources recorded here"
    ) in done.stderr
    assert _searches(machine) == 0
    assert machine.creates() == 0
    assert tables(root) == before


def _command(machine: Machine, answers: list[Answer], *args: str) -> None:
    """Run one lifecycle command for instance 9 on the renting machine's state."""
    proof = machine.rig.owner.account
    root = machine.rig.access.root
    at = Desk(machine.folder, root, ScriptedTransport(answers), proof, ["yes"])
    build = forget_command if args[0] == "forget" else DESTROY
    done = at.invoke(build, *args[1:])
    assert done.exit_code == 0, (done.stderr, done.exception)


@pytest.mark.parametrize(
    ("answers", "args"),
    [
        ([LIVE, LIVE, DELETED, EMPTY], ("destroy", "vast:9", "--yes")),
        ([EMPTY, EMPTY], ("forget", "--instance", "vast:9")),
        ([EMPTY, EMPTY], ("forget", "--instance", "vast:9", "--force")),
    ],
    ids=["destroy", "forget", "force"],
)
def test_renting_works_again_afterwards(
    tmp_path: Path, answers: list[Answer], args: tuple[str, ...]
) -> None:
    machine = Machine(tmp_path)
    rented(machine.rig.bound)
    root = machine.rig.access.root
    damaged(root, HOURLY)
    before = saved_rates(root)
    assert machine.run("vast:77", "--yes").exit_code == 1
    _command(machine, list(answers), *args)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert machine.creates() == 1
    assert saved_rates(root)[: len(before)] == before
