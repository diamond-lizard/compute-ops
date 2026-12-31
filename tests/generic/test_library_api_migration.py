#!/usr/bin/env python3
# Check the supported migration call on absent, current, older and newer state.
"""State is real and local; no call here changes it."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from migration_source_support import fingerprint, upgrade
from older_state_support import mark_older

from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.migration_source import preview_source
from compute_ops.core.state.schema import SCHEMA_VERSION
from compute_ops.maintenance import MigrationPreview, migrate_state
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path


def unasked(_: MigrationPreview) -> bool:
    message = "No confirmation expected"
    raise AssertionError(message)


def test_absent_state_is_reported_without_creating_it(tmp_path: Path) -> None:
    root = tmp_path / "state"
    result = migrate_state(root, unasked, fingerprint)
    assert (result.outcome, result.preview, result.backup) == ("absent", None, None)
    assert not root.exists()


def test_current_state_is_left_unchanged_without_asking(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    before = preview_source(root, capture)
    assert migrate_state(root, unasked, fingerprint).outcome == "current"
    assert preview_source(root, capture) == before
    assert not (root / "backups").exists()


def _revision(path: Path) -> int:
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        row = db.execute("SELECT revision FROM installation").fetchone()
    return int(row[0])


@pytest.mark.parametrize("version", [1, 2, 3, 4, SCHEMA_VERSION - 1])
def test_an_older_schema_is_refused_unchanged(tmp_path: Path, version: int) -> None:
    root = tmp_path / "state"
    install(root)
    path = root / "active" / DATABASE
    mark_older(path, version)
    before = _revision(path), path.read_bytes()
    refusal = f"No supported migration from state schema {version};"
    with pytest.raises(StateError, match=refusal):
        migrate_state(root, unasked, fingerprint)
    assert (_revision(path), path.read_bytes()) == before
    assert not (root / "backups").exists()


def test_a_newer_schema_is_refused_without_a_backup(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    upgrade(root)
    path = root / "active" / DATABASE
    before = path.read_bytes()
    with pytest.raises(StateError, match="No supported migration"):
        migrate_state(root, unasked, fingerprint)
    assert path.read_bytes() == before
    assert not (root / "backups").exists()


def test_a_foreign_database_is_refused_unchanged(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    path = root / "active" / DATABASE
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        db.execute("PRAGMA application_id = 42")
    before = path.read_bytes()
    with pytest.raises(StateError, match="Unrecognized state database"):
        migrate_state(root, unasked, fingerprint)
    assert path.read_bytes() == before
    assert not (root / "backups").exists()
