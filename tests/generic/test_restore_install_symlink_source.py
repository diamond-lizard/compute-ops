#!/usr/bin/env python3
# Refuse symlinked or aliased paths that are unsafe; show the real resolved ones.
"""A final link refuses; a linked ancestor resolves and the real path is shown."""

import shutil
from typing import TYPE_CHECKING

from restore_install_scenes import plain
from restore_install_script import Script
from restore_install_support import Setup, run
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.install_kinds import Decision, RefusalKind
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Refused

if TYPE_CHECKING:
    from pathlib import Path


def test_symlinked_backup_name_is_refused_before_any_prompt(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(fx.backup, target_is_directory=True)
    script = Script(tmp_path / "state")
    result = run(tmp_path, fx, script, Setup(source=link))
    assert isinstance(result, Refused)
    assert result.kind is RefusalKind.UNSAFE_INPUT
    assert result.path == link
    assert script.asked == []
    assert not (tmp_path / "state").exists()


def test_linked_ancestor_resolves_and_the_real_path_is_shown(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    alias = tmp_path / "alias"
    alias.symlink_to(fx.backup.parent, target_is_directory=True)
    named = alias / fx.backup.name
    script = Script(tmp_path / "state")
    result = run(tmp_path, fx, script, Setup(source=named))
    assert isinstance(result, Installed)
    assert script.previews[0].base.scope.source == fx.backup.resolve()


def test_symlinked_active_tree_is_a_hard_refusal(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    plain(tmp_path)
    root = tmp_path / "state"
    (root / "active").rename(tmp_path / "away")
    (root / "active").symlink_to(tmp_path / "away")
    script = Script(root)
    assert isinstance(run(tmp_path, fx, script), Refused)
    assert script.asked == []


def test_backup_inside_the_active_tree_is_refused(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    plain(tmp_path)
    inside = tmp_path / "state" / "active" / "saved"
    shutil.copytree(fx.backup, inside)
    script = Script(tmp_path / "state")
    assert isinstance(run(tmp_path, fx, script, Setup(source=inside)), Refused)
    assert script.asked == []


def test_guard_less_root_through_a_linked_ancestor_installs(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    real = tmp_path / "real"
    (real / "state").mkdir(parents=True, mode=0o700)
    (real / "state" / "keep.txt").write_bytes(b"unrelated")
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)
    locks: list[bool] = []
    probe = Decision.RESTORE
    script = Script(
        alias / "state",
        hooks={probe: lambda: locks.append((real / "state" / "writer.lock").exists())},
    )
    result = run(tmp_path, fx, script, Setup(root=alias / "state"))
    assert isinstance(result, Installed)
    assert locks == [False]
    scope = script.previews[0].base.scope
    assert scope.destination == real.resolve() / "state" / "active"
    assert real.resolve() / "state" / "keep.txt" in scope.preserved
    assert (real / "state" / "keep.txt").read_bytes() == b"unrelated"
