#!/usr/bin/env python3
# Keep the scratch directory away from the backup and private to its owner.
"""A refused scratch parent is refused before anything is created anywhere."""

from typing import TYPE_CHECKING

import pytest
from restore_verify_support import make, tree

from compute_ops.core.state.restore_verify import verify_backup
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("where", ["", "known-hosts"])
def test_scratch_at_or_below_the_source_is_refused_before_creation(
    tmp_path: Path, where: str
) -> None:
    fx = make(tmp_path)
    before = tree(fx.backup)
    alias = tmp_path / "alias"
    alias.symlink_to(fx.backup.parent)
    for scratch in (fx.backup / where, alias / fx.backup.name / where):
        with pytest.raises(StateError, match="inside the backup"):
            verify_backup(fx.backup, scratch)
    assert tree(fx.backup) == before


def test_scratch_that_is_a_link_is_refused(tmp_path: Path) -> None:
    fx = make(tmp_path)
    alias = tmp_path / "alias"
    alias.symlink_to(fx.scratch)
    with pytest.raises(StateError, match="Cannot open the scratch"):
        verify_backup(fx.backup, alias)


def test_scratch_must_be_private(tmp_path: Path) -> None:
    fx = make(tmp_path)
    fx.scratch.chmod(0o755)
    with pytest.raises(StateError, match="private state directory"):
        verify_backup(fx.backup, fx.scratch)
    assert list(fx.scratch.iterdir()) == []
