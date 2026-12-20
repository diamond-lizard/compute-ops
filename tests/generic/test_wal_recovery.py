#!/usr/bin/env python3
# Exercise actual WAL-only commits and independent SQLite backup reads with make pytest.
"""The last committed frames must not disappear from a logical snapshot."""

import shutil
import sqlite3
from contextlib import closing
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from state_support import SECOND
from wal_support import committed, fresh, sidecar

from compute_ops.core.state.bindings import account_id
from compute_ops.core.state.database import change, snapshot, verify_integrity
from compute_ops.core.state.installation import installation
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.transactions import Stamp, inspect_state, stamp

if TYPE_CHECKING:
    from pathlib import Path


def _only_main(root: Path, path: Path, initial: Stamp) -> None:
    """Demonstrate the loss on a sacrificial copy, never on an open database."""
    shutil.copyfile(sidecar(root, ""), path)
    with closing(sqlite3.connect(path, autocommit=True)) as stale:
        verify_integrity(stale)
        assert inspect_state(stale) == initial
        assert account_id(stale, SECOND.provider) is None


def test_wal_only_commit_survives_reader_and_backup(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = committed(root)
    expected = replace(first, revision=2)
    active = root / "active"
    witness = (root / RECEIPT).read_bytes()
    marker = (active / MARKER).read_bytes()
    _only_main(root, tmp_path / "without-wal.sqlite", first)
    with installation(root) as tree, snapshot(tree) as db:
        assert stamp(db) == expected
        assert account_id(db, SECOND.provider) == SECOND.account_id
        with closing(sqlite3.connect(":memory:", autocommit=True)) as copy:
            db.backup(copy)
            verify_integrity(copy)
            assert inspect_state(copy) == expected
            assert account_id(copy, SECOND.provider) == SECOND.account_id
    assert inspect_installation(root).observed == expected
    assert inspect_installation(root).recovery is None
    assert (root / RECEIPT).read_bytes() == witness
    assert (active / MARKER).read_bytes() == marker
    assert not list((active / "operations").iterdir())
    assert not list((active / "known-hosts").iterdir())
    _only_main(root, tmp_path / "after-reader.sqlite", first)


def test_missing_shm_rebuilds_without_an_application_write(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = committed(root)
    sidecar(root, "-shm").unlink()
    result = local_evidence(root)
    assert result.observed == replace(first, revision=2)
    assert (SECOND.provider, SECOND.account_id) in result.bindings


def test_expected_revision_detects_external_wal_loss_on_copy(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = committed(root)
    expected = local_evidence(root)
    assert expected.observed == replace(first, revision=2)
    # All processes have closed. Omit WAL and SHM only on this negative control.
    lost = tmp_path / "lost"
    shutil.copytree(root, lost, ignore=shutil.ignore_patterns("*-wal", "*-shm"))
    assert local_evidence(lost).observed == first
    with writer(lost), pytest.raises(StateError, match="refresh"):
        expected.require_current(local_evidence(lost))
    assert local_evidence(root) == expected


def test_clean_close_without_sidecars_is_readable(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = fresh(root)
    with (
        writer(root) as owner,
        installation(root, owner) as tree,
        change(tree.path, tree, first, SECOND) as db,
    ):
        assert account_id(db, SECOND.provider) == SECOND.account_id
    assert not sidecar(root, "-wal").exists()
    assert not sidecar(root, "-shm").exists()
    assert inspect_installation(root).observed == replace(first, revision=2)
