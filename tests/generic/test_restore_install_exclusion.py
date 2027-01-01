#!/usr/bin/env python3
# Check with the test suite that no second writer enters while active is replaced.
"""A child restores and pauses around the real rename; this process contends."""

import multiprocessing
from typing import TYPE_CHECKING

import pytest
from restore_exclusion_support import restore_paused
from restore_install_scenes import plain
from restore_install_support import ident
from restore_stage_fixtures import consistent

from compute_ops.core.state.layout_entries import MARKER
from compute_ops.core.state.locks import WriterBusyError, writer

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path


def _compete(root: Path) -> None:
    """Fail to take the writer while the restoring process holds it."""
    with pytest.raises(WriterBusyError, match="retry later"), writer(root):
        pytest.fail("a second writer entered during replacement")


def _receive(channel: Connection) -> str:
    assert channel.poll(30)
    return channel.recv_bytes().decode()


def _active(root: Path) -> str:
    """Read which installation the active marker names."""
    return (root / "active" / MARKER).read_text().split()[-1]


def test_a_competing_writer_is_excluded_on_both_sides_of_the_switch(
    tmp_path: Path,
) -> None:
    first = plain(tmp_path)
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    ctx = multiprocessing.get_context("spawn")
    parent, worker = ctx.Pipe()
    args = (root, fx.backup, fx.scratch, worker)
    child = ctx.Process(target=restore_paused, args=args)
    child.start()
    worker.close()
    try:
        assert _receive(parent) == "before"
        _compete(root)
        assert _active(root) == first.installation_id
        parent.send_bytes(b"go")
        assert _receive(parent) == "after"
        _compete(root)
        switched = _active(root)
        parent.send_bytes(b"go")
        installed = _receive(parent)
        child.join(timeout=30)
        assert child.exitcode == 0
    finally:
        parent.close()
        if child.is_alive():
            child.kill()
            child.join(timeout=15)
        child.close()
    assert switched == installed != first.installation_id
    with writer(root):
        assert ident(root) == installed
