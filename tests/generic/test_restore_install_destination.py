#!/usr/bin/env python3
# Bind consent to the exact outgoing directory, not only its records.
"""A logically identical clone of the active tree is a different destination."""

import shutil
from typing import TYPE_CHECKING

from restore_install_scenes import plain
from restore_install_script import Script
from restore_install_support import ident, run
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.install_kinds import Decision, Difference
from compute_ops.core.recovery.install_results import Changed

if TYPE_CHECKING:
    from pathlib import Path


def test_equivalent_clone_of_the_active_tree_is_a_changed_destination(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    first = plain(tmp_path)
    root = tmp_path / "state"

    def clone() -> None:
        shutil.copytree(root / "active", tmp_path / "clone")
        (root / "active").rename(tmp_path / "original")
        (tmp_path / "clone").rename(root / "active")

    script = Script(root, hooks={Decision.RESTORE: clone})
    result = run(tmp_path, fx, script)
    assert isinstance(result, Changed)
    assert result.difference is Difference.DESTINATION
    assert ident(root) == first.installation_id
    assert (tmp_path / "original").is_dir()
    assert list(root.glob("stage-*")) == []
