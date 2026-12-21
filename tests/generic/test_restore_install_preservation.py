#!/usr/bin/env python3
# Keep the backup, the siblings and the writer exactly as they were.
"""A backup under the root's own backups directory is allowed and untouched."""

import shutil
from typing import TYPE_CHECKING

from restore_install_scenes import plain
from restore_install_script import Accounts, Script
from restore_install_support import Setup, run
from restore_stage_fixtures import consistent
from restore_verify_support import tree

from compute_ops.core.recovery.install_published import Installed

if TYPE_CHECKING:
    from pathlib import Path


def test_backup_under_the_root_is_allowed_and_kept(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    plain(tmp_path)
    root = tmp_path / "state"
    saved = root / "backups" / "saved"
    shutil.copytree(fx.backup, saved)
    original = tree(fx.backup)
    before = tree(saved)
    accounts = Accounts()
    result = run(tmp_path, fx, Script(root), Setup(source=saved, accounts=accounts))
    assert isinstance(result, Installed)
    assert tree(saved) == before
    assert tree(fx.backup) == original
    assert accounts.calls == []
    assert (root / "active").is_dir()
