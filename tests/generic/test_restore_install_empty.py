#!/usr/bin/env python3
# Restore into an existing empty root that holds unrelated siblings.
"""No coordination files exist before consent; siblings are never touched."""

from typing import TYPE_CHECKING

from restore_install_script import YES, Script
from restore_install_support import run
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.install_kinds import Decision
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Declined
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path


def _empty(tmp_path: Path) -> Path:
    root = tmp_path / "state"
    root.mkdir(mode=0o700)
    (root / "keep.txt").write_bytes(b"unrelated")
    (root / "backups").mkdir()
    return root


def _names(root: Path) -> list[str]:
    return sorted(path.name for path in root.iterdir())


def test_declined_restore_leaves_an_empty_root_untouched(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = _empty(tmp_path)
    script = Script(root, answers={**YES, Decision.RESTORE: False})
    assert run(tmp_path, fx, script) == Declined(decision=Decision.RESTORE)
    assert _names(root) == ["backups", "keep.txt"]


def test_install_keeps_every_unrelated_sibling(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = _empty(tmp_path)
    assert isinstance(run(tmp_path, fx, Script(root)), Installed)
    assert (root / "keep.txt").read_bytes() == b"unrelated"
    assert (root / "backups").is_dir()
    assert (root / "active").is_dir()
    assert (root / "writer.lock").is_file()


def test_root_holding_only_a_writer_lock_is_read_under_it(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    with writer(root, create=True):
        pass
    assert _names(root) == ["writer.lock"]
    assert isinstance(run(tmp_path, fx, Script(root)), Installed)
    assert (root / "active").is_dir()
