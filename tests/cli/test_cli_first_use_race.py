#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_first_use_race.py
"""What changes during the storage question never publishes the wrong state."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from cli_rent_support import Machine

from compute_ops.api import LocalState, VastSession
from compute_ops.maintenance import DurableStorage, bind_state

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops import VerifiedAccount


@pytest.mark.parametrize("later", ["0009:other", None], ids=["changed", "lost"])
def test_proof_that_differs_after_the_question_publishes_nothing(
    tmp_path: Path, later: str | None
) -> None:
    proofs: list[VerifiedAccount | None] = []

    def answer(_: str) -> str:
        shown = machine.rig.bound.account
        proofs.append(None if later is None else replace(shown, account_id=later))
        return "yes"

    def prove(_: str) -> VerifiedAccount | None:
        return proofs[-1] if proofs else machine.rig.bound.account

    machine = Machine(tmp_path, answer, prove=prove)
    root = tmp_path / "fresh"
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 1
    assert "no state was published" in done.stderr
    assert not (root / "active").exists()
    assert not (root / "publication.v1").exists()
    assert machine.creates() == 0


def test_state_created_meanwhile_for_another_account_is_kept(tmp_path: Path) -> None:
    root = tmp_path / "fresh"

    def bound_elsewhere(_: str) -> str:
        rig = machine.rig
        other = replace(rig.bound.account, account_id="0009:other")
        local = LocalState(root, rig.access.clock)
        session = VastSession(rig.client, lambda _: other, local)
        bind_state(session, DurableStorage(tmp_path))
        return "yes"

    machine = Machine(tmp_path, bound_elsewhere)
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 1
    assert "Account binding mismatch" in done.stderr
    assert machine.creates() == 0
