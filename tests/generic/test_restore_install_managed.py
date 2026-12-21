#!/usr/bin/env python3
# Replace a managed installation that holds nothing unresolved.
"""Only active changes; the root, siblings and writer lock stay as they were."""

from typing import TYPE_CHECKING

import pytest
from restore_install_scenes import plain
from restore_install_script import YES, Script
from restore_install_support import ident, run
from restore_stage_fixtures import active_state, consistent

from compute_ops.core.recovery.install_kinds import Decision
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Declined

if TYPE_CHECKING:
    from pathlib import Path


def test_replacement_keeps_siblings_and_the_writer_lock(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    first = plain(tmp_path)
    (root / "keep.txt").write_bytes(b"unrelated")
    lock = (root / "writer.lock").stat().st_ino
    result = run(tmp_path, fx, Script(root))
    assert isinstance(result, Installed)
    new = result.stamp.installation_id
    assert new not in (first.installation_id, fx.manifest.installation_id)
    assert ident(root) == new
    assert (root / "keep.txt").read_bytes() == b"unrelated"
    assert (root / "writer.lock").stat().st_ino == lock
    assert list(root.glob("stage-*")) == []


@pytest.mark.parametrize("answer", [False, None])
def test_final_confirmation_must_be_explicitly_true(
    tmp_path: Path, *, answer: bool | None
) -> None:
    fx = consistent(tmp_path)
    plain(tmp_path)
    before = active_state(tmp_path / "state", tmp_path / "before")
    script = Script(tmp_path / "state", answers={**YES, Decision.RESTORE: answer})
    assert run(tmp_path, fx, script) == Declined(decision=Decision.RESTORE)
    assert active_state(tmp_path / "state", tmp_path / "after") == before


def test_preview_lists_exactly_the_entries_that_are_preserved(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    plain(tmp_path)
    root = tmp_path / "state"
    (root / "keep.txt").write_bytes(b"unrelated")
    script = Script(root, answers={**YES, Decision.RESTORE: False})
    run(tmp_path, fx, script)
    shown = set(script.previews[0].base.scope.preserved)
    assert shown == {path for path in root.iterdir() if path.name != "active"}
    assert root / "keep.txt" in shown
