#!/usr/bin/env python3
# Replace, or refuse to replace, an installation whose recovery is incomplete.
"""Every destination is gated by a real restoration; backups are real too."""

from dataclasses import replace
from typing import TYPE_CHECKING

from pin_support import fingerprints
from resource_fixtures import adopted
from restore_install_scenes import gated, plain
from restore_install_script import Script, clock
from restore_install_support import Setup, gate, ident, run
from restore_preflight_support import fresh_unclear
from restore_stage_fixtures import consistent
from state_fixtures import Bound
from state_support import ACCOUNT

from compute_ops.core.recovery.install_kinds import Decision, RefusalKind
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.state.backup import backup_state
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_another_snapshot_replaces_the_incomplete_recovery(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    first = gated(tmp_path, fx)
    assert isinstance(first, Installed)
    # a later backup of the same source keeps everything the first one protects
    source = tmp_path / "source"
    bound = Bound(source, ACCOUNT, local_evidence(source).observed)
    adopted(bound, "vol-5", ResourceKind.VOLUME)
    other = replace(fx, backup=backup_state(source, fingerprints).path)
    root = tmp_path / "state"
    script = Script(root)
    second = run(tmp_path, other, script, Setup(now=clock(5000)))
    assert isinstance(second, Installed)
    assert script.asked == [Decision.PROGRESS_LOSS, Decision.RESTORE]
    assert second.receipt.snapshot_id != first.receipt.snapshot_id
    assert second.stamp.installation_id != first.stamp.installation_id
    assert gate(root) == [(second.receipt.snapshot_id, 5001, None, 5000)]


def test_an_unresolved_create_refuses_replacing_an_incomplete_recovery(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    (tmp_path / "held").mkdir()
    with fresh_unclear(tmp_path / "held") as (execution, _):
        sent = execution.attempt
    held = backup_state(tmp_path / "held" / "state", fingerprints).path
    plain(tmp_path)
    root = tmp_path / "state"
    installed = run(tmp_path, replace(fx, backup=held), Script(root))
    assert isinstance(installed, Installed)
    before = (gate(root), ident(root))
    script = Script(root)
    result = run(tmp_path, fx, script)
    assert isinstance(result, Refused)
    assert result.kind is RefusalKind.BLOCKED
    assert result.preview is not None
    lost = result.preview.base.comparison.lost_creates
    assert sent.label in {c.old.attempt.label for c in lost}
    assert script.asked == []
    assert (gate(root), ident(root)) == before
    assert list(root.glob("stage-*")) == []
