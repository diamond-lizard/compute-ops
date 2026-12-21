#!/usr/bin/env python3
# Check restore inputs and anchors before consent, creating nothing, with make pytest.
"""Absent, guard-less and guarded roots; legitimate backups under backups stay."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from publication_support import storage

from compute_ops.core.state.restore_anchor import require_anchored
from compute_ops.core.state.restore_separation import require_separate_inputs
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.publication_context import Storage


def _media(tmp_path: Path, *protected: Path) -> Storage:
    return replace(storage(tmp_path), protected=protected)


def _names(path: Path) -> list[str]:
    return sorted(item.name for item in path.iterdir())


def _dir(path: Path) -> Path:
    path.mkdir(parents=True)
    return path


def test_anchor_matches_absent_and_partial_roots_without_creating_them(
    tmp_path: Path,
) -> None:
    require_anchored(tmp_path / "a" / "b", storage(tmp_path))
    _dir(tmp_path / "c")
    require_anchored(tmp_path / "c" / "d" / "e", storage(tmp_path))
    assert _names(tmp_path) == ["c"]
    assert _names(tmp_path / "c") == []


def test_root_outside_every_anchor_is_refused(tmp_path: Path) -> None:
    anchor = _dir(tmp_path / "anchor")
    with pytest.raises(StateError, match="qualified"):
        require_anchored(tmp_path / "other", storage(anchor))


def test_backup_under_backups_is_allowed_on_an_unguarded_root(tmp_path: Path) -> None:
    root = _dir(tmp_path / "root")
    root.chmod(0o700)
    backup = _dir(root / "backups" / "b1")
    require_separate_inputs(root, _media(tmp_path, backup))
    assert _names(root) == ["backups"]


def _place(kind: str, tmp_path: Path, root: Path) -> Path:
    if kind == "root":
        return root
    if kind == "parent":
        return tmp_path
    if kind == "alias":
        (tmp_path / "alias").symlink_to(root)
        return tmp_path / "alias"
    names = {"active": "active", "stage": "stage-1", "temp": "Publication-Tmp-1"}
    return _dir(root / names[kind] / "b")


@pytest.mark.parametrize("kind", ["root", "parent", "alias", "active", "stage", "temp"])
def test_protected_input_overlapping_the_root_is_refused(
    tmp_path: Path, kind: str
) -> None:
    root = _dir(tmp_path / "root")
    root.chmod(0o700)
    protected = _place(kind, tmp_path, root)
    before = _names(root)
    with pytest.raises(StateError):
        require_separate_inputs(root, _media(tmp_path, protected))
    assert _names(root) == before


def test_absent_root_refuses_a_containing_input_and_stays_absent(
    tmp_path: Path,
) -> None:
    root = tmp_path / "new"
    elsewhere = _dir(tmp_path / "elsewhere")
    require_separate_inputs(root, _media(tmp_path, elsewhere))
    with pytest.raises(StateError, match="contains"):
        require_separate_inputs(root, _media(tmp_path, tmp_path))
    assert not root.exists()
