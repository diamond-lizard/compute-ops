#!/usr/bin/env python3
# Exercise short installation guards and writer lifetimes with make pytest.
"""Guarding local reads never requires, replaces or releases the writer lock."""

import fcntl
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from pathlib import Path

import pytest
from installation_support import install
from state_support import ACCOUNT

from vast_engine.state.database import change, snapshot
from vast_engine.state.installation import Installation, installation
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.locks import WriterBusyError, writer
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence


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


def test_database_grant_is_exact_and_expires_before_switch(tmp_path: Path) -> None:
    first = install(tmp_path)
    with (
        installation(tmp_path) as reader,
        snapshot(reader.path) as db,
        pytest.raises(StateError, match="Writer required"),
    ):
        reader.require_writer(reader.path)
    with writer(tmp_path) as owner:
        with installation(tmp_path, owner) as tree:
            path = tree.path
            _check_scope(tree)
        with (
            installation_guard(tmp_path, exclusive=owner),
            pytest.raises(sqlite3.ProgrammingError, match="closed"),
        ):
            db.execute("SELECT 1")
        with (
            pytest.raises(StateError, match="Expired"),
            change(path, tree, first, ACCOUNT),
        ):
            pytest.fail("expired grant allowed a write")


def _check_scope(tree: Installation) -> None:
    """Neither a different name nor a copy is a valid writer grant."""
    path = tree.path
    with pytest.raises(StateError, match="exact"):
        tree.require_writer(path.with_name("other"))
    with pytest.raises(StateError, match="copied"):
        copy(tree).require_writer(path)
