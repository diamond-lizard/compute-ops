#!/usr/bin/env python3
# Restore into a genuinely absent root; nothing exists before consent.
"""The preview creates nothing; consent installs one gated snapshot."""

from typing import TYPE_CHECKING

from restore_install_script import YES, Accounts, Script
from restore_install_support import Setup, gate, ident, run
from restore_stage_fixtures import consistent
from restore_verify_support import tree

from compute_ops.core.recovery.install_kinds import Decision, NextStep
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Declined

if TYPE_CHECKING:
    from pathlib import Path


def test_declined_restore_creates_nothing(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    script = Script(tmp_path / "state", answers={**YES, Decision.RESTORE: None})
    assert run(tmp_path, fx, script) == Declined(decision=Decision.RESTORE)
    assert not (tmp_path / "state").exists()
    assert script.asked == [Decision.RESTORE]


def test_consent_installs_one_gated_snapshot(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    before = tree(fx.backup)
    script, accounts = Script(root), Accounts()
    result = run(tmp_path, fx, script, Setup(accounts=accounts))
    assert isinstance(result, Installed)
    (shown,) = script.previews
    scope = shown.base.scope
    assert (scope.source, scope.destination) == (fx.backup.resolve(), root / "active")
    assert scope.snapshot_id == result.receipt.snapshot_id
    assert gate(root) == [(scope.snapshot_id, 1000, None, None)]
    assert ident(root) == result.stamp.installation_id
    assert result.next_step is NextStep.ASSESS_RECOVERY
    assert accounts.calls == []
    assert tree(fx.backup) == before
    assert list(fx.scratch.iterdir()) == []
