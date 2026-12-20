#!/usr/bin/env python3
# Check safe first use and existing lock paths with make pytest.
"""Never replace a missing managed lock or follow unsafe entries."""

import os
import stat
from typing import TYPE_CHECKING

import pytest

from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_read_existing_does_not_prepare_missing_state(tmp_path: Path) -> None:
    root = tmp_path / "state"
    with pytest.raises(StateError, match="Cannot lock"), writer(root):
        pytest.fail("missing state should not be created")
    assert not root.exists()
    with pytest.raises(StateError, match=r"Missing writer\.lock"), writer(tmp_path):
        pytest.fail("a non-creating writer needs an existing lock")
    assert not list(tmp_path.iterdir())
    with writer(root, create=True):
        assert stat.S_IMODE(root.stat().st_mode) == 0o700
        assert stat.S_IMODE((root / "writer.lock").stat().st_mode) == 0o600


@pytest.mark.parametrize("entry", ["active", "installation.lock"])
def test_missing_lock_over_managed_state_is_not_recreated(
    tmp_path: Path,
    entry: str,
) -> None:
    (tmp_path / entry).touch()
    with (
        pytest.raises(StateError, match="managed state"),
        writer(tmp_path, create=True),
    ):
        pytest.fail("missing lock must not split ownership")
    assert not (tmp_path / "writer.lock").exists()


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "fifo", "directory", "public"])
def test_unsafe_lock_entries_are_not_repaired(tmp_path: Path, kind: str) -> None:
    path = tmp_path / "writer.lock"
    original = tmp_path / "existing"
    original.write_bytes(b"preserve")
    original.chmod(0o600)
    if kind == "symlink":
        path.symlink_to(original)
    elif kind == "hardlink":
        path.hardlink_to(original)
    elif kind == "fifo":
        os.mkfifo(path, 0o600)
    elif kind == "directory":
        path.mkdir(mode=0o700)
    else:
        path.touch()
        path.chmod(0o640)
    before = path.lstat()
    with (
        pytest.raises(StateError, match=r"private|linked"),
        writer(tmp_path, create=True),
    ):
        pytest.fail("an unsafe lock must not grant ownership")
    assert os.path.samestat(before, path.lstat())
    assert before.st_mode == path.lstat().st_mode
    assert original.read_bytes() == b"preserve"


def test_root_swap_invalidates_borrowed_owner(tmp_path: Path) -> None:
    root = tmp_path / "root"
    with writer(root, create=True) as owner:
        root.rename(tmp_path / "old")
        root.mkdir(mode=0o700)
        with pytest.raises(StateError, match="changed"):
            owner.require_root(root)
    assert not list(root.iterdir())
