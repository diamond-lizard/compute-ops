#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_admission.py
"""Through the public composition: what rent-instance rents and what it refuses."""

from contextlib import nullcontext
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest
from cli_rent_support import Machine
from composed_rental_support import bound_root, composed_session
from ownership_wire import UNPROVEN, Owned
from report_support import tree_state
from test_vast_rental_volumes import ROW
from vast_rental_wire_support import NEW, USER, answer
from vast_volume_readiness_support import GuestSsh

if TYPE_CHECKING:
    from contextlib import AbstractContextManager
    from pathlib import Path

    from compute_ops.api import LocalState, RetryConfig, VastSession

MOUNT = ("--mount-path", "/data")


@dataclass
class LiveMachine(Machine):
    """Open sessions as the public opener does, under the real account verifier."""

    team: int | None = None
    owned: Owned = field(init=False)

    def __post_init__(self) -> None:
        """Answer the two ownership reads in front of the rental wire."""
        super().__post_init__()
        self.owned = Owned(self.rig.wire, USER, team=self.team)

    def session(
        self, key: str, local: LocalState, _retry: RetryConfig
    ) -> AbstractContextManager[VastSession]:
        """Compose the session over the scripted wire."""
        del key
        return nullcontext(composed_session(self.owned, local))


@pytest.mark.parametrize("existing", ["state", "no-state"])
def test_a_rental_without_a_volume_is_rented_after_one_create(
    tmp_path: Path, existing: str
) -> None:
    machine = LiveMachine(tmp_path, lambda _: "yes")
    fresh = existing == "no-state"
    root = tmp_path / "fresh" if fresh else bound_root(tmp_path / "live")
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 0, done.stderr
    assert machine.creates() == 1
    assert "Rented instance vast:4242" in done.stdout
    assert ("No records were found" in done.stderr) is fresh


def attaching(machine: LiveMachine) -> None:
    """List volume 9, linked to the instance once one exists, and mounted there."""
    ssh, wire = GuestSsh(), machine.wire
    ssh.root = "/volumes/V.9/_data"
    machine.rig.ssh = ssh

    def listed() -> None:
        users = [NEW] if wire.record else []
        wire.volumes = answer({"volumes": [{**ROW, "instances": users}]})

    wire.during = listed


def test_an_existing_volume_is_shown_then_attached(tmp_path: Path) -> None:
    machine = LiveMachine(tmp_path)
    attaching(machine)
    root = bound_root(tmp_path / "live")
    args = ("--volume", "vast:9", *MOUNT)
    done = machine.run("vast:77", *args, "--yes", state_dir=str(root))
    assert done.exit_code == 0, done.stderr
    assert "Listed by Vast now: size 200 GiB" in done.stderr
    assert "This volume already bills for storage" in done.stderr
    assert "vast.status: active" in done.stderr
    assert "Rate accepted when you bought it" not in done.stderr
    assert "Attached volume vast:9" in done.stdout
    assert machine.creates() == 1


def test_an_unproven_account_sends_no_create(tmp_path: Path) -> None:
    machine = LiveMachine(tmp_path, team=5)
    root = bound_root(tmp_path / "live")
    before = tree_state(root)
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 1, done.stderr
    assert UNPROVEN in done.stderr
    assert machine.owned.others == []
    assert tree_state(root) == before
