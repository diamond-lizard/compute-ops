#!/usr/bin/env python3
# Check root identity and namespace states around the writer.
"""Changed roots stop; damaged or lost roots are told apart; nothing is guessed."""

import shutil
from typing import TYPE_CHECKING

from restore_install_scenes import plain
from restore_install_script import Script
from restore_install_support import ident, run
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.install_kinds import Decision, Difference
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Changed, Refused

if TYPE_CHECKING:
    from pathlib import Path


def test_replaced_empty_root_during_a_prompt_stops(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    root.mkdir(mode=0o700)

    def swap() -> None:
        root.rename(tmp_path / "moved")
        root.mkdir(mode=0o700)

    script = Script(root, hooks={Decision.RESTORE: swap})
    result = run(tmp_path, fx, script)
    assert isinstance(result, Changed)
    assert result.difference is Difference.ROOT
    assert list(root.iterdir()) == []


def test_managed_entries_without_a_writer_lock_are_refused(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    plain(tmp_path)
    (root / "writer.lock").unlink()
    script = Script(root)
    result = run(tmp_path, fx, script)
    assert isinstance(result, Refused)
    assert script.asked == []


def test_lost_active_tree_is_acknowledged_and_replaced(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    first = plain(tmp_path)
    root = tmp_path / "state"
    shutil.move(root / "active", tmp_path / "away")
    script = Script(root)
    result = run(tmp_path, fx, script)
    assert isinstance(result, Installed)
    assert script.asked == [Decision.UNCERTAINTY, Decision.RESTORE]
    assert result.receipt.inspection_gap is not None
    assert "lost_active" in result.receipt.inspection_gap
    assert ident(root) != first.installation_id


def test_absent_root_created_during_a_prompt_stops_before_any_writer(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    script = Script(root, hooks={Decision.RESTORE: lambda: root.mkdir(mode=0o700)})
    result = run(tmp_path, fx, script)
    assert isinstance(result, Changed)
    assert result.difference is Difference.ROOT
    assert list(root.iterdir()) == []


def test_unrelated_sibling_added_during_a_prompt_stops(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    first = plain(tmp_path)
    root = tmp_path / "state"
    script = Script(root, hooks={Decision.RESTORE: (root / "new.txt").touch})
    result = run(tmp_path, fx, script)
    assert isinstance(result, Changed)
    assert result.difference is Difference.ROOT
    assert ident(root) == first.installation_id
    assert list(root.glob("stage-*")) == []
