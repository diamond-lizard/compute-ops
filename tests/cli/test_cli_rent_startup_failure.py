#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_startup_failure.py
"""A rental whose startup fails destroys its one instance and says why."""

from typing import TYPE_CHECKING

import pytest
from cli_rent_startup_wire import SAID, Broken
from cli_rent_support import Machine
from test_cli_rent_login import Deletable

if TYPE_CHECKING:
    from pathlib import Path

NEVER = 999  # no read names the endpoint
EXITED: dict[str, object] = {"actual_status": "exited"}
HOSTLESS = EXITED | {"ssh_host": None, "ssh_port": None}
FLAWED = EXITED | {"ssh_host": "Bad Host"}


@pytest.mark.parametrize(
    ("wire", "status", "after", "logins"),
    [
        (Broken(NEVER), "loading", 30.0, 0),
        (Broken(NEVER, unshown=range(1, 3)), "loading", 30.0, 0),
        (Broken(), "loading", 30.0, 3),
        (Broken(2), "loading", 30.0, 1),
        (Broken(2, {3: {"actual_status": "running"}}), "loading", 50.0, 3),
        (Broken(changed={1: HOSTLESS}), "exited", 0.0, 0),
        (Broken(changed={0: FLAWED}), "exited", 0.0, 0),
    ],
    ids=[
        "endpoint-wait",
        "endpoint-wait-with-unshown-reads",
        "ssh-wait",
        "late-endpoint",
        "running-at-the-endpoint-check",
        "exited-without-host-at-the-endpoint-check",
        "exited-with-a-flawed-endpoint",
    ],
)
def test_a_failed_startup_ends_the_rental(
    tmp_path: Path, wire: Broken, status: str, after: float, logins: int
) -> None:
    machine = Machine(tmp_path, wire=wire)
    wire.clock, machine.rig.ssh.up = machine.rig.clock, False
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, done.stderr
    assert f"(status {status}: {SAID}); try an offer on another" in done.stderr
    assert (machine.creates(), len(wire.sent("DELETE"))) == (1, 1)
    assert wire.began is not None
    assert wire.deleted == wire.began + after
    tried = [line for line in machine.rig.ssh.commands if line[0] == "ssh"]
    assert len(tried) == logins


def test_a_timed_out_startup_names_its_stage_and_limit(tmp_path: Path) -> None:
    machine = Machine(tmp_path, wire=Deletable())
    machine.rig.ssh.up = False
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, done.stderr
    assert len(machine.rig.wire.sent("DELETE")) == 1
    assert (
        "InstanceNeverReadyError: the instance did not become ready; startup stage "
        "timed out: no working SSH with a recorded host key on vast:4242 within "
        "600s; last seen: ssh: connect to host: Connection refused"
    ) in done.stderr
