#!/usr/bin/env python3
# Check reused ancestor barriers and mount mismatches with make pytest.
"""Existing directories are not proof their parent entries were synchronized."""

import errno
import os
from contextlib import ExitStack
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from compute_ops.core.state.filesystem import Filesystem, native_filesystem
from compute_ops.core.state.filesystem_probe import qualify
from compute_ops.core.state.filesystem_sync import Anchor, sync_chain
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import writer
from compute_ops.core.state.managed_paths import directory_identity, pin_directory
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def _anchor(path: Path, fs: Filesystem) -> Anchor:
    """Supply only a disposable test anchor, independent of the state root."""
    with ExitStack() as stack:
        fd = pin_directory(stack, path)
        return Anchor(path, directory_identity(fd), fs.mount(fd))


@pytest.mark.parametrize("reuse", [False, True])
def test_sync_through_provisioned_ancestor(tmp_path: Path, *, reuse: bool) -> None:
    fs = native_filesystem()
    anchor = _anchor(tmp_path, fs)
    middle = tmp_path / "intermediate"
    root = middle / "state"
    if reuse:
        middle.mkdir(mode=0o700)
        root.mkdir(mode=0o700)
    flushed: list[int] = []

    def record(fd: int) -> None:
        fs.sync_directory(fd)
        flushed.append(os.fstat(fd).st_ino)

    observed = replace(fs, sync_directory=record)
    with (
        writer(root, create=True) as owner,
        installation_guard(root, exclusive=owner, prepare=True) as guard,
    ):
        assert qualify(guard, observed, (anchor,)) == anchor.mount
    assert flushed[:3] == [path.stat().st_ino for path in (root, middle, tmp_path)]
    assert not (root / "active").exists()


def test_failed_parent_barrier_stops_before_probe(tmp_path: Path) -> None:
    fs = native_filesystem()
    anchor = _anchor(tmp_path, fs)
    root = tmp_path / "state"
    root.mkdir(mode=0o700)

    def fail_parent(fd: int) -> None:
        if directory_identity(fd) == anchor.identity:
            raise OSError(errno.EIO, "failed parent sync")
        fs.sync_directory(fd)

    with (
        writer(root, create=True) as owner,
        installation_guard(root, exclusive=owner, prepare=True) as guard,
        pytest.raises(StateError, match="failed parent sync"),
    ):
        qualify(guard, replace(fs, sync_directory=fail_parent), (anchor,))
    assert {p.name for p in root.iterdir()} == {"writer.lock", "installation.lock"}


def test_refuse_replaced_or_wrong_mount_anchor(tmp_path: Path) -> None:
    fs = native_filesystem()
    anchor = _anchor(tmp_path, fs)
    root = tmp_path / "state"
    with (
        writer(root, create=True) as owner,
        installation_guard(root, exclusive=owner, prepare=True) as guard,
    ):
        with pytest.raises(StateError, match="ancestor changed"):
            sync_chain(guard, replace(anchor, identity=(0, 0)), fs)
        with pytest.raises(StateError, match="outside"):
            sync_chain(guard, _anchor(root, fs), fs)
        wrong = replace(anchor.mount, mount_id=anchor.mount.mount_id + 1)
        with pytest.raises(StateError, match="crosses a mount"):
            sync_chain(guard, replace(anchor, mount=wrong), fs)
        with pytest.raises(StateError, match="No qualified"):
            qualify(guard, fs, (replace(anchor, mount=wrong),))
