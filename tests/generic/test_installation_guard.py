#!/usr/bin/env python3
# Exercise short installation guards and writer lifetimes with make pytest.
"""Guarding local reads never requires, replaces or releases the writer lock."""

import fcntl
import os
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from typing import TYPE_CHECKING

import pytest
from installation_support import install

from compute_ops.core.state.installation import installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path


def _contended(root: Path, mode: int) -> None:
    """Probe on an independent open description without waiting on a test failure."""
    with (
        (root / "installation.lock").open("rb") as stream,
        pytest.raises(BlockingIOError),
    ):
        fcntl.flock(stream, mode | fcntl.LOCK_NB)


def test_sharing_and_exclusion_leave_writer_held(tmp_path: Path) -> None:
    first = install(tmp_path)
    lock = tmp_path / "installation.lock"
    before = lock.stat()
    with writer(tmp_path) as owner, ThreadPoolExecutor(1) as pool:
        with installation(tmp_path, owner) as tree:
            future = pool.submit(local_evidence, tmp_path)
            assert future.result(timeout=10).observed == first
            _contended(tmp_path, fcntl.LOCK_EX)
            tree.require_writer(tree.path)
        with installation_guard(tmp_path, exclusive=owner):
            _contended(tmp_path, fcntl.LOCK_SH)
        with pytest.raises(WriterBusyError), writer(tmp_path):
            pytest.fail("installation guard released the writer")
    assert os.path.samestat(before, lock.stat())


def test_no_upgrade_or_cross_scope_use(tmp_path: Path) -> None:
    install(tmp_path)
    alias = tmp_path / "alias"
    alias.symlink_to(tmp_path, target_is_directory=True)
    with writer(tmp_path) as owner, installation_guard(tmp_path) as guard:
        with pytest.raises(StateError, match="Exclusive"):
            guard.require_exclusive()
        with pytest.raises(StateError, match="foreign"):
            copy(guard).directory()
        with (
            pytest.raises(StateError, match="upgrade"),
            installation_guard(alias, exclusive=owner),
        ):
            pytest.fail("a nested upgrade must not wait on itself")
    with pytest.raises(StateError, match="Expired"):
        guard.directory()
