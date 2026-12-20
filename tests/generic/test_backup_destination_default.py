#!/usr/bin/env python3
# Check the generated destination below the private backups directory.
"""Only a fresh private directory is created; anything else is validated or refused."""

import os
import stat
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from backup_destination_support import listing, make_root, opened, outside

from compute_ops.core.state.filesystem import Filesystem, native_filesystem
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def recording(synced: list[int]) -> Filesystem:
    real = native_filesystem()

    def sync(fd: int) -> None:
        synced.append(os.fstat(fd).st_ino)
        real.sync_directory(fd)

    return replace(real, sync_directory=sync)


def test_absent_backups_is_created_private_and_the_root_synced(
    tmp_path: Path,
) -> None:
    root = make_root(tmp_path)
    synced: list[int] = []
    with opened(root, filesystem=recording(synced)) as dest:
        assert dest.default
        assert dest.parent.path == root / "backups"
        assert dest.final == "backup-20261217T010203Z-t1"
        assert os.fstat(dest.parent.fd).st_ino == (root / "backups").stat().st_ino
    assert stat.S_IMODE((root / "backups").stat().st_mode) == 0o700
    assert synced == [root.stat().st_ino]
    assert listing(root / "backups") == []


def test_existing_backups_is_reused_without_another_root_sync(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    with opened(root, suffix="a") as first:
        name = first.final
    (root / "backups" / name).mkdir(mode=0o700)
    synced: list[int] = []
    with opened(root, filesystem=recording(synced), suffix="b") as second:
        assert second.final != name
    assert synced == []
    assert listing(root / "backups") == [name]


@pytest.mark.parametrize("kind", ["symlink", "file", "shared"])
def test_unsafe_backups_is_refused_unchanged(tmp_path: Path, kind: str) -> None:
    root = make_root(tmp_path)
    path = root / "backups"
    if kind == "symlink":
        path.symlink_to(outside(tmp_path))
    elif kind == "file":
        path.write_text("data")
    else:
        path.mkdir()
        path.chmod(0o755)
    before = listing(tmp_path)
    with pytest.raises(StateError, match="private"), opened(root):
        pass
    assert listing(tmp_path) == before


def test_name_collision_and_bad_component_are_refused(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    with opened(root, suffix="a") as first:
        taken = first.final
    (root / "backups" / taken).mkdir(mode=0o700)
    with pytest.raises(StateError, match="already exists"), opened(root, suffix="a"):
        pass
    with pytest.raises(StateError, match="one backup name"), opened(root, suffix="a/b"):
        pass
    assert listing(root / "backups") == [taken]
