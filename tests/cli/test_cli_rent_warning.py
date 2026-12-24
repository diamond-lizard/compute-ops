#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_warning.py
"""An unrecorded labelled resource is warned about; a stray instance also stops."""

from typing import TYPE_CHECKING

import pytest
from cli_rent_support import Machine
from state_fixtures import committed
from vast_rental_wire_support import RUNNING, answer

from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

UNRECORDED = {**RUNNING, "id": 5, "label": f"compute_ops_{'a' * 32}"}
FOREIGN = {**UNRECORDED, "label": "someone_else"}


def machine_with_stray(folder: Path) -> Machine:
    machine = Machine(folder)
    machine.wire.record = dict(UNRECORDED)
    return machine


@pytest.mark.parametrize("volumes", [[], "unreadable"], ids=["complete", "partial"])
def test_a_stray_instance_is_warned_about_once_and_stops_the_rental(
    tmp_path: Path, volumes: object
) -> None:
    machine = machine_with_stray(tmp_path)
    machine.wire.volumes = answer({"volumes": volumes})
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, done.stderr
    warning = f"no local record in state directory {machine.rig.access.root}"
    assert done.stderr.count(warning) == 1
    assert warning not in done.stdout
    assert "destroy-instance vast:5" in done.stderr
    assert machine.creates() == 0


def test_state_changing_during_the_check_does_not_stop_the_rental(
    tmp_path: Path,
) -> None:
    machine = machine_with_stray(tmp_path)
    machine.wire.record = dict(FOREIGN)
    rig = machine.rig

    def bump() -> None:
        account = rig.bound.account
        with writer(rig.access.root) as owner, committed(owner, account) as db:
            db.execute("UPDATE installation SET revision = revision")

    machine.wire.during = bump
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    assert "Could not check for unrecorded resources" in done.stderr
    assert "no local record" not in done.stderr
    assert machine.creates() == 1
