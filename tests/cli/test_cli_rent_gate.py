#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_gate.py
"""rent-instance refuses an unverified create before any question or request."""

from typing import TYPE_CHECKING

import pytest
from cli_rent_support import Machine
from fake_terminal import unexpected_prompt
from report_support import tree_state

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops import VerifiedAccount


@pytest.mark.parametrize("existing", ["state", "no-state"])
def test_a_proven_owner_cannot_rent_from_the_command_line(
    tmp_path: Path, existing: str
) -> None:
    proofs: list[str] = []

    def prove(key: str) -> VerifiedAccount | None:
        proofs.append(key)
        return machine.rig.bound.account

    machine = Machine(tmp_path, unexpected_prompt, prove=prove, instance_creation=False)
    fresh = tmp_path / "fresh"
    root = machine.rig.access.root if existing == "state" else fresh
    before = tree_state(machine.rig.access.root)
    done = machine.run("vast:77", state_dir=str(root))
    assert done.exit_code == 1, done.stderr
    assert "has not been verified. Nothing was sent or recorded." in done.stderr
    assert "No state exists yet" not in done.stderr
    assert "About to rent" not in done.stderr
    assert machine.rig.wire.requests == []
    assert proofs == []
    assert tree_state(machine.rig.access.root) == before
    assert not fresh.exists()
