#!/usr/bin/env python3
# Exercise WAL sidecar permissions with real unprivileged operations and make pytest.
"""Refuse unwritable files or exposed sidecars without losing committed rows."""

import os
import sqlite3
import stat
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from state_support import ACCOUNT, SECOND
from wal_permission_support import files, unmasked_pending
from wal_support import committed, sidecar

from compute_ops.core.state.bindings import bind
from compute_ops.core.state.database import change
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp

COMMITTED = {(item.provider, item.account_id) for item in (ACCOUNT, SECOND)}
THIRD = replace(SECOND, provider="third")


def _write(root: Path, first: Stamp) -> None:
    expected = replace(first, revision=2)
    with (
        writer(root) as owner,
        installation(root, owner) as tree,
        change(tree.path, tree, expected, ACCOUNT) as db,
    ):
        bind(db, THIRD)


def _committed_rows(root: Path, first: Stamp) -> None:
    evidence = local_evidence(root)
    assert evidence.observed == replace(first, revision=2)
    assert set(evidence.bindings) == COMMITTED


@pytest.mark.parametrize("suffix", ["", "-wal", "-shm"])
def test_unwritable_component_refuses_writes_without_loss(
    tmp_path: Path, suffix: str
) -> None:
    root = tmp_path / "state"
    first = committed(root)
    protected = sidecar(root, suffix)
    before = files(root)
    protected.chmod(0o400)
    try:
        assert not os.access(protected, os.W_OK), "Run as an unprivileged user"
        _committed_rows(root, first)
        with pytest.raises(StateError, match="not saved") as failure:
            _write(root, first)
        cause = failure.value.__cause__
        assert isinstance(cause, sqlite3.OperationalError)
        assert cause.sqlite_errorcode & 0xFF == sqlite3.SQLITE_READONLY
        _committed_rows(root, first)
        assert files(root) == before
    finally:
        protected.chmod(0o600)
    _committed_rows(root, first)
    _write(root, first)
    assert local_evidence(root).observed == replace(first, revision=3)


@pytest.mark.parametrize("suffix", ["-wal", "-shm"])
def test_pending_sidecars_are_private_and_must_stay_so(
    tmp_path: Path, suffix: str
) -> None:
    root = tmp_path / "state"
    with unmasked_pending(root) as first:
        assert sidecar(root, "-wal").stat().st_size > 0
        for name in ("-wal", "-shm"):
            info = sidecar(root, name).lstat()
            assert stat.S_ISREG(info.st_mode)
            assert stat.S_IMODE(info.st_mode) == 0o600
            assert info.st_uid == os.geteuid()
        sidecar(root, suffix).chmod(0o640)
        with pytest.raises(StateError, match="private"):
            local_evidence(root)
        sidecar(root, suffix).chmod(0o600)
        _committed_rows(root, first)
