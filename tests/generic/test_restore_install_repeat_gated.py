#!/usr/bin/env python3
# Replace an incomplete recovery with another gated copy.
"""Lost progress needs its own acknowledgement; every install is a new recovery."""

from typing import TYPE_CHECKING

import pytest
from restore_install_changes import AT, adopt_in_recovery
from restore_install_scenes import gated
from restore_install_script import YES, Script, clock
from restore_install_support import Setup, gate, ident, run
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.install_kinds import Decision
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Declined
from compute_ops.core.state.recovery_progress import Action
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("answer", [False, None])
def test_discarding_progress_needs_its_own_acknowledgement(
    tmp_path: Path, *, answer: bool | None
) -> None:
    fx = consistent(tmp_path)
    first = gated(tmp_path, fx)
    assert isinstance(first, Installed)
    root = tmp_path / "state"
    before = gate(root)
    script = Script(root, answers={**YES, Decision.PROGRESS_LOSS: answer})
    assert run(tmp_path, fx, script) == Declined(decision=Decision.PROGRESS_LOSS)
    assert script.asked == [Decision.PROGRESS_LOSS]
    assert (gate(root), ident(root)) == (before, first.stamp.installation_id)


def test_acknowledged_repeat_is_a_new_pending_recovery(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    first = gated(tmp_path, fx)
    assert isinstance(first, Installed)
    root = tmp_path / "state"
    script = Script(root)
    second = run(tmp_path, fx, script, Setup(now=clock(5000)))
    assert isinstance(second, Installed)
    assert script.asked == [Decision.PROGRESS_LOSS, Decision.RESTORE]
    lost = script.previews[0].progress
    assert lost is not None
    assert lost.snapshot_id == first.receipt.snapshot_id
    assert second.stamp.installation_id != first.stamp.installation_id
    assert second.receipt.snapshot_id == first.receipt.snapshot_id
    assert (second.receipt.progress_loss_ack_at, second.receipt.installed_at) == (
        5000,
        5001,
    )
    assert gate(root) == [(second.receipt.snapshot_id, 5001, None, 5000)]


def test_known_resolutions_that_would_be_lost_are_shown(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    assert isinstance(gated(tmp_path, fx), Installed)
    adopt_in_recovery(tmp_path)
    script = Script(tmp_path / "state", answers={**YES, Decision.PROGRESS_LOSS: False})
    run(tmp_path, fx, script)
    (seen,) = script.previews[0].interventions
    assert (seen.action, seen.kind, seen.native_id, seen.at) == (
        Action.ADOPT,
        ResourceKind.VOLUME,
        "vol-9",
        AT,
    )
