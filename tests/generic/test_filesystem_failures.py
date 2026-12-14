#!/usr/bin/env python3
# Exercise refusal and cleanup around atomic filesystem calls with make pytest.
"""A failed capability check must never publish or disturb an unrelated tree."""

import errno
import os
from dataclasses import replace
from pathlib import Path

import pytest
from installation_support import install

from vast_engine.state.filesystem import Filesystem, native_filesystem
from vast_engine.state.filesystem_probe import probe_filesystem
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.locks import writer
from vast_engine.state.native_rename import Move
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence


def _refuse(root: Path, fs: Filesystem, error: int) -> None:
    first = install(root)
    before = set(root.iterdir())
    with (
        writer(root) as owner,
        installation_guard(root, exclusive=owner) as guard,
        pytest.raises(StateError, match="Cannot prove") as failed,
    ):
        probe_filesystem(guard, fs)
    assert isinstance(failed.value.__cause__, OSError)
    assert failed.value.__cause__.errno == error
    assert set(root.iterdir()) == before
    assert local_evidence(root).observed == first


@pytest.mark.parametrize("mode", list(Move))
@pytest.mark.parametrize("error", [errno.EACCES, errno.EXDEV, errno.ENOTSUP])
def test_no_rename_fallback(tmp_path: Path, mode: Move, error: int) -> None:
    fs = native_filesystem()

    def deny(parent: int, source: str, target: str, operation: Move) -> None:
        if mode is operation:
            raise OSError(error, "rename refused")
        fs.rename(parent, source, target, operation)

    _refuse(tmp_path, replace(fs, rename=deny), error)


def test_file_sync_failure_preserves_live_state(tmp_path: Path) -> None:
    def full(_: int) -> None:
        raise OSError(errno.ENOSPC, "storage full")

    _refuse(tmp_path, replace(native_filesystem(), sync_file=full), errno.ENOSPC)


@pytest.mark.parametrize("failed", list(Move))
def test_parent_sync_failure_never_repeats_a_move(tmp_path: Path, failed: Move) -> None:
    fs = native_filesystem()
    completed: list[Move] = []
    refused = False

    def record(parent: int, source: str, target: str, operation: Move) -> None:
        fs.rename(parent, source, target, operation)
        completed.append(operation)

    def fail_once(fd: int) -> None:
        nonlocal refused
        if completed and completed[-1] == failed and not refused:
            assert os.path.samestat(tmp_path.stat(), os.fstat(fd))
            refused = True
            raise OSError(errno.EIO, "parent sync failed after rename")
        fs.sync_directory(fd)

    adapter = replace(fs, rename=record, sync_directory=fail_once)
    _refuse(tmp_path, adapter, errno.EIO)
    assert completed.count(failed) == 1
    assert completed[-1] == failed


def test_probe_cleanup_cannot_delete_an_unrelated_replacement(tmp_path: Path) -> None:
    fs = native_filesystem()
    install(tmp_path)

    def substitute(parent: int, source: str, dest: str, mode: Move) -> None:
        fs.rename(parent, source, dest, mode)
        (tmp_path / dest).rename(tmp_path / "saved")
        (tmp_path / dest).mkdir(mode=0o700)

    with (
        writer(tmp_path) as owner,
        installation_guard(tmp_path, exclusive=owner) as guard,
        pytest.raises(StateError, match="Cannot identify probe directory"),
    ):
        probe_filesystem(guard, replace(fs, rename=substitute))
    assert (tmp_path / "saved" / "proof").read_bytes() == b"first"
    (untouched,) = tmp_path.glob(".publication-check-*")
    assert not list(untouched.iterdir())
