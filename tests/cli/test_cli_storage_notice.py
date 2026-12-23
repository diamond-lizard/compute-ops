#!/usr/bin/env python3
# Check why a durable ancestor was chosen, and what is said, with make pytest.
"""Directories are only opened for reading; mount identities are injected."""

import os
from dataclasses import dataclass
from pathlib import Path

import pytest

from compute_ops.cli.ancestor_climb import ClimbStop
from compute_ops.cli.durable_ancestor import (
    DurableAncestor,
    durable_ancestor,
    storage_notice,
)
from compute_ops.core.state.filesystem import Filesystem, Mount, native_filesystem


@dataclass(frozen=True)
class _OneMountId(Filesystem):
    """Report one mount ID everywhere, on another device outside ``inside``."""

    inside: frozenset[int] | None = None

    def mount(self, fd: int) -> Mount:
        """Identify the open directory by its inode alone."""
        elsewhere = self.inside is not None and os.fstat(fd).st_ino not in self.inside
        return Mount(int(elsewhere), 1)


def _one_mount_id(*inside: Path) -> _OneMountId:
    native = native_filesystem()
    inodes = frozenset(path.stat().st_ino for path in inside) if inside else None
    return _OneMountId(native.rename, native.identify, native.sync_file, inside=inodes)


def test_a_climb_with_no_edge_ends_at_the_namespace_root(tmp_path: Path) -> None:
    found = durable_ancestor(tmp_path / "state", _one_mount_id())
    assert (found.path, found.stop) == (Path("/"), ClimbStop.NAMESPACE_ROOT)
    assert not found.requires_declaration


def test_a_device_change_alone_is_not_a_verified_edge(tmp_path: Path) -> None:
    disk = tmp_path / "disk"
    disk.mkdir()
    found = durable_ancestor(disk / "state", _one_mount_id(disk))
    assert (found.path, found.stop) == (disk, ClimbStop.DEVICE_CHANGE)
    assert found.requires_declaration


def test_a_replaced_directory_on_the_same_mount_is_not_the_one_seen(
    tmp_path: Path,
) -> None:
    disk = tmp_path / "disk"
    disk.mkdir()
    seen = durable_ancestor(disk / "state", _one_mount_id(disk))
    disk.rename(tmp_path / "moved")
    disk.mkdir()
    found = durable_ancestor(disk / "state", _one_mount_id(disk))
    assert (found.path, found.stop, found.mount) == (seen.path, seen.stop, seen.mount)
    assert found != seen


@pytest.mark.parametrize("stop", [ClimbStop.MOUNT_EDGE, ClimbStop.NAMESPACE_ROOT])
def test_a_verified_location_asks_for_no_declaration(stop: ClimbStop) -> None:
    ancestor = DurableAncestor(Path("/srv/disk"), stop, Mount(1, 2), (1, 3))
    notice = storage_notice(ancestor)
    assert "/srv/disk" in notice
    assert "persistent local storage" in notice
    assert "same path after every restart" in notice
    assert "declares" not in notice
    assert ("where a mount begins" in notice) is (stop is ClimbStop.MOUNT_EDGE)


@pytest.mark.parametrize(
    ("stop", "reason"),
    [
        (ClimbStop.UNREADABLE, "/srv/locked cannot be read."),
        (ClimbStop.DEVICE_CHANGE, "/srv/locked is on another device under the same"),
    ],
)
def test_an_unverified_parent_entry_is_named_and_declared(
    stop: ClimbStop, reason: str
) -> None:
    ancestor = DurableAncestor(Path("/srv/locked/disk"), stop, Mount(1, 2), (1, 3))
    notice = storage_notice(ancestor)
    assert reason in notice
    assert "entry for /srv/locked/disk in /srv/locked." in notice
    assert "persistent local storage" in notice
    assert "declares that this entry was set up and synced" in notice
