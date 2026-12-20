#!/usr/bin/env python3
# The workspace keeps the first failure and never deletes a directory not its own.
"""Untrusted cleanup is a note on the body error, or raised after a clean body."""

from typing import TYPE_CHECKING

import pytest

from compute_ops.core.state.restore_verify_scratch import pinned_scratch
from compute_ops.core.state.restore_verify_workspace import workspace
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.restore_verify_scratch import Scratch


def _scratch(tmp_path: Path) -> Path:
    scratch = tmp_path / "scratch"
    scratch.mkdir(mode=0o700)
    return scratch


def _replaced(parent: Scratch, *, fail: bool) -> None:
    """Swap another directory in under the workspace name, then leave the body."""
    with workspace(parent) as space:
        space.path.rename(parent.path / "moved")
        space.path.mkdir()
        if fail:
            message = "body failed first"
            raise RuntimeError(message)


def test_cleanup_failure_is_a_note_on_the_body_error(tmp_path: Path) -> None:
    scratch = _scratch(tmp_path)
    failing = pytest.raises(RuntimeError, match="body failed first")
    with pinned_scratch(scratch, frozenset()) as parent, failing as caught:
        _replaced(parent, fail=True)
    assert any("replaced" in note for note in caught.value.__notes__)
    assert len(list(scratch.iterdir())) == 2


def test_cleanup_failure_after_a_clean_body_is_raised(tmp_path: Path) -> None:
    scratch = _scratch(tmp_path)
    failing = pytest.raises(StateError, match="replaced; kept untouched")
    with pinned_scratch(scratch, frozenset()) as parent, failing:
        _replaced(parent, fail=False)
    assert len(list(scratch.iterdir())) == 2
