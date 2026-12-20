#!/usr/bin/env python3
# Logical foreign-key damage, the declared size cap and workspace cleanup on failure.
"""Each case needs a real database or a real exhausted resource, never a patch."""

import os
import resource
import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from restore_verify_support import make, refuse, resign

from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.restore_verify_scratch import pinned_scratch
from compute_ops.core.state.restore_verify_workspace import workspace
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.restore_verify_scratch import Scratch

_ORPHAN = """INSERT INTO pin_write (slot, source, endpoint, expected_fingerprint,
    attempt_id, started_at, installation_id, started_revision)
    VALUES (?, 'independent', 'host', 'fp', NULL, 0, 'x', 1)"""


def test_foreign_key_violation_is_refused_though_integrity_check_passes(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    with closing(sqlite3.connect(fx.backup / NAME)) as db:
        db.execute(_ORPHAN, (1 << 40,))
        db.commit()
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() != []
    resign(fx)
    error = refuse(fx, StateError, "Broken state references")
    assert not isinstance(error, SnapshotMismatchError)


def test_database_larger_than_its_manifest_declares_is_refused(tmp_path: Path) -> None:
    fx = make(tmp_path)
    with (fx.backup / NAME).open("ab") as stream:
        stream.write(b"\0")
    refuse(fx, SnapshotMismatchError, "larger than its manifest declares")


def _open_without_descriptors(parent: Scratch) -> None:
    """Try to make a workspace while every new descriptor number is refused."""
    spare = os.dup(parent.fd)
    os.close(spare)
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    resource.setrlimit(resource.RLIMIT_NOFILE, (spare, hard))
    try:
        with workspace(parent):
            pass
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))


def test_workspace_that_cannot_be_opened_leaves_nothing_behind(tmp_path: Path) -> None:
    scratch = tmp_path / "scratch"
    scratch.mkdir(mode=0o700)
    refused = pytest.raises(OSError, match=r"\[Errno 24\]")
    with pinned_scratch(scratch, frozenset()) as parent, refused:
        _open_without_descriptors(parent)
    assert list(scratch.iterdir()) == []
