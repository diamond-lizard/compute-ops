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
from vast_rental_wire_support import USER, answer

if TYPE_CHECKING:
    from contextlib import AbstractContextManager
    from pathlib import Path

    from compute_ops.api import LocalState, RetryConfig, VastSession

MOUNT = ("--mount-path", "/data")
VOLUMES = {
    "new": (
        ("--create-volume", "--new-volume-gb", "128", *MOUNT),
        "verified only as unsupported",
    ),
    "existing": (
        ("--volume", "vast:9", *MOUNT),
        "renting with existing volume vast:9 is not supported yet",
    ),
}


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


@pytest.mark.parametrize(("args", "text"), VOLUMES.values(), ids=VOLUMES)
def test_a_volume_rental_is_refused_with_nothing_sent_or_written(
    tmp_path: Path, args: tuple[str, ...], text: str
) -> None:
    machine = LiveMachine(tmp_path)
    machine.wire.volumes = answer({"volumes": [ROW]})
    root = bound_root(tmp_path / "live")
    before = tree_state(root)
    done = machine.run("vast:77", *args, "--yes", state_dir=str(root))
    assert done.exit_code == 1, done.stderr
    assert text in done.stderr
    assert "About to rent" not in done.stderr
    assert machine.creates() == 0
    assert tree_state(root) == before


def test_an_unproven_account_sends_no_create(tmp_path: Path) -> None:
    machine = LiveMachine(tmp_path, team=5)
    root = bound_root(tmp_path / "live")
    before = tree_state(root)
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 1, done.stderr
    assert UNPROVEN in done.stderr
    assert machine.owned.others == []
    assert tree_state(root) == before
