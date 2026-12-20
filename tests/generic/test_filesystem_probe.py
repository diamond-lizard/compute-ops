#!/usr/bin/env python3
# Prove real guarded filesystem capability with make pytest.
"""A successful scratch exchange never confers durable deployment authority."""

import fcntl
import os
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from operation_support import start

from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.filesystem_probe import probe_filesystem, qualify
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path


def _excluded(root: Path) -> None:
    with pytest.raises(WriterBusyError), writer(root):
        pytest.fail("competing writer entered the probe")
    with (
        (root / "installation.lock").open("rb") as stream,
        pytest.raises(BlockingIOError),
    ):
        fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)


def test_real_moves_leave_active_state_intact(tmp_path: Path) -> None:
    stamp = install(tmp_path)
    backup = tmp_path / "backups"
    backup.mkdir()
    (backup / "keep").write_bytes(b"untouched")
    before = {item.name: item.stat().st_ino for item in tmp_path.iterdir()}
    native = native_filesystem()
    calls: list[Move | str] = []

    def rename(parent: int, src: str, dst: str, mode: Move) -> None:
        _excluded(tmp_path)
        native.rename(parent, src, dst, mode)
        calls.append(mode)

    def sync(fd: int) -> None:
        native.sync_directory(fd)
        if os.path.samestat(os.fstat(fd), tmp_path.stat()):
            _excluded(tmp_path)
            calls.append("root")

    fs = replace(native, rename=rename, sync_directory=sync)
    with writer(tmp_path) as owner, installation_guard(tmp_path, exclusive=owner) as g:
        mount = probe_filesystem(g, fs)
        assert mount == native.mount(g.directory())
        with pytest.raises(StateError, match="No qualified"):
            qualify(g, fs, ())
    assert calls == [Move.EXCLUSIVE, "root", Move.EXCHANGE, "root", "root"]
    assert {item.name: item.stat().st_ino for item in tmp_path.iterdir()} == before
    assert (backup / "keep").read_bytes() == b"untouched"
    assert local_evidence(tmp_path).observed == stamp


def test_reader_or_expired_guard_cannot_switch(tmp_path: Path) -> None:
    install(tmp_path)
    fs = native_filesystem()
    with (
        installation_guard(tmp_path) as reader,
        pytest.raises(StateError, match="Exclusive"),
    ):
        probe_filesystem(reader, fs)
    with writer(tmp_path) as owner:
        with installation_guard(tmp_path, exclusive=owner) as guard:
            guard.require_exclusive()
        with pytest.raises(StateError, match="Expired"):
            fs.switch(guard, "left", "right", Move.EXCHANGE)


def test_active_only_guard_does_not_authorise_a_switch(tmp_path: Path) -> None:
    install(tmp_path)
    fs = native_filesystem()
    with writer(tmp_path) as owner:
        start(owner)
        with (
            installation_guard(tmp_path, exclusive=owner, active_only=True) as guard,
            pytest.raises(StateError, match="still running"),
        ):
            fs.switch(guard, "left", "right", Move.EXCHANGE)
