#!/usr/bin/env python3
# Refuse backups of a spoiled source or copy, with make pytest.
"""A failed verification publishes no backup and changes nothing in the source."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from backup_tamper_support import REFUSALS, Tamper, broken_reference, newer_schema
from installation_support import install
from migration_source_support import fingerprint

from compute_ops.core.state.backup import backup_state
from compute_ops.core.state.backup_snapshot import copy_snapshot
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import SCHEMA_VERSION, StateError

if TYPE_CHECKING:
    from pathlib import Path


def older_schema(db: sqlite3.Connection) -> None:
    """Declare a schema from before this release."""
    db.execute(f"PRAGMA user_version = {SCHEMA_VERSION - 1}")


def spoil(root: Path, tamper: Tamper) -> None:
    """Change the closed live database outside the tool."""
    path = root / "active" / "state.sqlite3"
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        tamper(db)


@pytest.mark.parametrize(
    ("tamper", "message"),
    [(newer_schema, "Newer state schema"), (older_schema, "Older state schema")],
)
def test_a_source_of_another_schema_is_refused_before_anything_is_created(
    tmp_path: Path, tamper: Tamper, message: str
) -> None:
    root = tmp_path / "state"
    install(root)
    spoil(root, tamper)
    with pytest.raises(StateError, match=message):
        backup_state(root, fingerprint)
    assert not (root / "backups").exists()


def test_a_source_with_a_broken_reference_publishes_nothing(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    spoil(root, broken_reference)
    with pytest.raises(StateError, match="Broken state references"):
        backup_state(root, fingerprint)
    assert list((root / "backups").iterdir()) == []


@pytest.mark.parametrize(("tamper", "message"), REFUSALS)
def test_a_copy_unlike_its_source_is_never_accepted(
    tmp_path: Path, tamper: Tamper, message: str
) -> None:
    root = tmp_path / "state"
    install(root)
    stage = tmp_path / "stage"
    stage.mkdir(mode=0o700)

    def copy(source: sqlite3.Connection, dest: sqlite3.Connection) -> None:
        source.backup(dest)
        dest.execute("PRAGMA foreign_keys = OFF")
        tamper(dest)

    with (
        writer(root) as owner,
        installation(root) as tree,
        snapshot(tree) as db,
        pytest.raises(StateError, match=message),
    ):
        copy_snapshot(db, owner, stage / NAME, copy)
