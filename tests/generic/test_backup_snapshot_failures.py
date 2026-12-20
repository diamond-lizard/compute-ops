#!/usr/bin/env python3
# Check that stale, altered or unsafe snapshot copies are never accepted.
"""Failed copies stay in the stage untouched; SQLite companions are never removed."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from state_support import SECOND

from compute_ops.core.state.backup_snapshot import copy_snapshot
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.backup_snapshot_writer import Copier


def stage(tmp_path: Path) -> Path:
    """Return the snapshot path inside a private stage directory."""
    directory = tmp_path / "stage"
    directory.mkdir()
    directory.chmod(0o700)
    return directory / NAME


def attempt(root: Path, path: Path, copy: Copier | None = None) -> None:
    """Run the copy under the real writer lock."""
    with writer(root) as owner, installation(root) as tree, snapshot(tree) as db:
        if copy is None:
            copy_snapshot(db, owner, path)
        else:
            copy_snapshot(db, owner, path, copy)


def test_stale_but_valid_database_is_rejected_and_kept(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    with closing(sqlite3.connect(":memory:", autocommit=True)) as stale:
        with installation(root) as tree, snapshot(tree) as db:
            db.backup(stale)
        with (
            writer(root) as owner,
            installation(root, owner) as tree,
            change(tree.path, tree, first, SECOND),
        ):
            pass
        path = stage(tmp_path)
        with pytest.raises(SnapshotMismatchError, match="stale"):
            attempt(root, path, lambda _source, dest: stale.backup(dest))
    assert path.is_file()
    assert [child.name for child in path.parent.iterdir()] == [NAME]


def test_altered_copy_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)

    def alter(source: sqlite3.Connection, dest: sqlite3.Connection) -> None:
        source.backup(dest)
        dest.execute("UPDATE installation SET revision = revision + 1")

    with pytest.raises(SnapshotMismatchError):
        attempt(root, stage(tmp_path), alter)
