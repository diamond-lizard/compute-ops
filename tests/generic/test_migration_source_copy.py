#!/usr/bin/env python3
# Check that the reopened copy is judged by the admitted reader and source evidence.
"""Altered and stale evidence is refused and the unverified copy is kept."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from migration_source_support import add_row, evidence_v2, upgrade

from compute_ops.core.state.backup_snapshot import copy_snapshot
from compute_ops.core.state.backup_snapshot_evidence import (
    Admission,
    SnapshotMismatchError,
)
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.migration_source import migration_snapshot

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.backup_snapshot_evidence import SnapshotEvidence
    from compute_ops.core.state.backup_snapshot_writer import Copier


def attempt(
    root: Path, path: Path, copy: Copier, observed: SnapshotEvidence | None = None
) -> None:
    """Copy the admitted source under the real writer lock."""
    with (
        writer(root) as owner,
        installation(root) as tree,
        migration_snapshot(tree, evidence_v2) as view,
    ):
        admission = Admission(evidence_v2, observed or view.evidence)
        copy_snapshot(view.db, owner, path, copy, admission)


def stage(tmp_path: Path) -> Path:
    directory = tmp_path / "stage"
    directory.mkdir(mode=0o700)
    return directory / NAME


def test_altered_copy_of_the_extra_table_is_refused_and_kept(tmp_path: Path) -> None:
    root = tmp_path / "source"
    install(root)
    upgrade(root)
    path = stage(tmp_path)

    def alter(source: sqlite3.Connection, dest: sqlite3.Connection) -> None:
        source.backup(dest)
        dest.execute("DELETE FROM extra")

    with pytest.raises(SnapshotMismatchError):
        attempt(root, path, alter)
    assert path.is_file()


def test_evidence_from_an_earlier_snapshot_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "source"
    install(root)
    upgrade(root)
    with installation(root) as tree, migration_snapshot(tree, evidence_v2) as view:
        earlier = view.evidence
    add_row(root, "two")
    path = stage(tmp_path)
    with pytest.raises(SnapshotMismatchError):
        attempt(root, path, sqlite3.Connection.backup, earlier)
    assert path.is_file()
