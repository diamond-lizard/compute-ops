#!/usr/bin/env python3
# Exercise the writer lock handoff and durable backup before changing schema.
"""All IO stays in disposable local SQLite installations."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from migration_atomic_support import adding_extra
from migration_source_support import evidence_v2, fingerprint
from migration_workflow_support import recipe

from compute_ops.core.state.backup_media import BackupMedia
from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.migration import _migrate
from compute_ops.core.state.migration_source import migration_snapshot, preview_source
from compute_ops.core.state.schema import SCHEMA_VERSION, StateError

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.migration_preview import MigrationPreview


def test_backup_is_verified_before_transform(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    before = preview_source(root, capture)
    seen: list[MigrationPreview] = []

    def approve(plan: MigrationPreview) -> bool:
        with writer(root):
            assert not plan.backup.parent.exists()
        seen.append(plan)
        return True

    def apply(db: sqlite3.Connection) -> None:
        with migration_snapshot(seen[0].backup / NAME, capture) as saved:
            assert saved.evidence == before
        adding_extra(db)

    result = _migrate(root, approve, fingerprint, BackupMedia(), recipe(apply))
    assert result.outcome == "migrated"
    assert result.preview == seen[0]
    versions = (seen[0].source_version, seen[0].target_version)
    assert versions == (SCHEMA_VERSION, SCHEMA_VERSION + 1)
    assert seen[0].changes == "Create and populate the extra table"
    assert seen[0].backup.parent == root / "backups"
    after = preview_source(root, evidence_v2)
    assert after.stamp.installation_id == before.stamp.installation_id
    assert after.stamp.revision == before.stamp.revision + 1
    assert after.bindings == before.bindings


def test_failed_transform_rolls_back_but_keeps_verified_backup(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    before = preview_source(root, capture)

    def fail(db: sqlite3.Connection) -> None:
        adding_extra(db)
        message = "Migration transform failed"
        raise StateError(message)

    with pytest.raises(StateError, match="Migration transform failed"):
        _migrate(root, lambda _: True, fingerprint, BackupMedia(), recipe(fail))
    assert preview_source(root, capture) == before
    (backup,) = (root / "backups").iterdir()
    with migration_snapshot(backup / NAME, capture) as saved:
        assert saved.evidence == before


def test_writer_contention_after_confirmation_preserves_source(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    before = preview_source(root, capture)
    with ExitStack() as contender:

        def approve(_: MigrationPreview) -> bool:
            contender.enter_context(writer(root))
            return True

        with pytest.raises(WriterBusyError):
            _migrate(root, approve, fingerprint, BackupMedia(), recipe())
    assert preview_source(root, capture) == before
    assert not (root / "backups").exists()
