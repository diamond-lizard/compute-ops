#!/usr/bin/env python3
# Check that unsafe snapshot destinations and incomplete closes are refused.
"""Existing files and SQLite companions are kept; nothing is ever deleted."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from installation_support import install

from compute_ops.core.state.backup_snapshot import copy_snapshot
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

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


def test_existing_files_are_refused_and_never_changed(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    path = stage(tmp_path)
    wal = path.with_name(NAME + "-wal")
    wal.write_bytes(b"frames")
    with pytest.raises(StateError, match="untouched"):
        attempt(root, path)
    assert wal.read_bytes() == b"frames"
    assert not path.exists()
    wal.unlink()
    path.write_bytes(b"earlier")
    with pytest.raises(StateError, match="untouched"):
        attempt(root, path)
    assert path.read_bytes() == b"earlier"


def test_name_and_expired_writer_are_refused(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    path = stage(tmp_path)
    with pytest.raises(StateError, match="must be named"):
        attempt(root, path.with_name("state.sqlite3"))
    with writer(root) as owner:
        pass
    with (
        installation(root) as tree,
        snapshot(tree) as db,
        pytest.raises(StateError, match="expired"),
    ):
        copy_snapshot(db, owner, path)
    assert not path.exists()


def test_incomplete_checkpoint_keeps_nonempty_wal(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    path = stage(tmp_path)
    held: list[sqlite3.Connection] = []

    def hold(source: sqlite3.Connection, dest: sqlite3.Connection) -> None:
        source.backup(dest)
        name = dest.execute("PRAGMA database_list").fetchone()[2]
        reader = sqlite3.connect(name, autocommit=True)
        held.append(reader)
        reader.execute("BEGIN")
        reader.execute("SELECT count(*) FROM sqlite_schema").fetchall()

    try:
        with pytest.raises(StateError, match="checkpoint incomplete"):
            attempt(root, path, hold)
        assert path.with_name(NAME + "-wal").stat().st_size > 0
    finally:
        for reader in held:
            reader.close()
