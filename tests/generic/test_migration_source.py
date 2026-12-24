#!/usr/bin/env python3
# Check admitted-schema backups against previews and the unchanged ordinary path.
"""A synthetic next version is admitted by its caller; production stops before it."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from migration_source_support import (
    EXTRA,
    VERSION,
    add_row,
    evidence_v2,
    fingerprint,
    upgrade,
)

from compute_ops.core.state.backup import backup_state
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.migration_source import (
    MigrationRequest,
    backup_source,
    preview_source,
)
from compute_ops.core.state.schema import TABLES, StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_admitted_schema_backs_up_after_a_matching_preview(tmp_path: Path) -> None:
    root = tmp_path / "source"
    install(root, pin=b"a local public test key")
    upgrade(root)
    preview = preview_source(root, evidence_v2)
    assert preview.schema_version == VERSION
    assert [name for name, _ in preview.table_digests][-1] == EXTRA
    assert not (root / "backups").exists()
    result = backup_source(
        root, fingerprint, MigrationRequest(evidence_v2, preview, "before-v2")
    )
    assert result.path == root / "backups" / "before-v2"
    manifest = result.manifest
    assert manifest.schema_version == VERSION
    assert [table.name for table in manifest.tables] == sorted((*TABLES, EXTRA))
    assert manifest.bindings == preview.bindings_digest
    assert len(manifest.pins) == 1
    assert [(d.slot, d.kind) for d in manifest.discrepancies] == [
        ("0000000000000001", "unrecorded_file")
    ]
    uri = f"{(result.path / NAME).as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as copy:
        assert copy.execute("SELECT note FROM extra").fetchall() == [("one",)]


def test_ordinary_backup_still_refuses_the_admitted_schema(tmp_path: Path) -> None:
    root = tmp_path / "source"
    install(root)
    upgrade(root)
    with pytest.raises(StateError, match="Newer state schema"):
        backup_state(root, fingerprint)
    assert not (root / "backups").exists()


def test_stale_preview_is_refused_before_anything_is_created(tmp_path: Path) -> None:
    root = tmp_path / "source"
    install(root)
    upgrade(root)
    preview = preview_source(root, evidence_v2)
    add_row(root, "two")
    with pytest.raises(SnapshotMismatchError):
        backup_source(root, fingerprint, MigrationRequest(evidence_v2, preview, "x"))
    assert not (root / "backups").exists()
