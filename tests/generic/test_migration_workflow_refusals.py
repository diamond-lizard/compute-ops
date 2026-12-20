#!/usr/bin/env python3
# Prove absent, busy, declined and changed installations are never upgraded.
"""Refusals before migration do not modify the source database."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from migration_source_support import fingerprint, upgrade
from migration_workflow_support import recipe

from compute_ops.core.state.backup_media import BackupMedia
from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.migration import _migrate, migrate_state
from compute_ops.core.state.migration_source import preview_source
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import atomic

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.migration_preview import MigrationPreview


def _unexpected(_: MigrationPreview) -> bool:
    message = "No confirmation expected"
    raise AssertionError(message)


def test_migration_does_not_create_or_change_current_state(tmp_path: Path) -> None:
    root = tmp_path / "state"
    assert migrate_state(root, _unexpected, fingerprint).outcome == "absent"
    assert not root.exists()
    root.mkdir(mode=0o700)
    assert migrate_state(root, _unexpected, fingerprint).outcome == "absent"
    assert list(root.iterdir()) == []
    install(root)
    before = preview_source(root, capture)
    assert migrate_state(root, _unexpected, fingerprint).outcome == "current"
    assert preview_source(root, capture) == before
    assert not (root / "backups").exists()
    upgrade(root)
    with pytest.raises(StateError, match="No supported migration"):
        migrate_state(root, _unexpected, fingerprint)
    assert not (root / "backups").exists()


def test_busy_declined_and_space_refusals(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    before = preview_source(root, capture)
    with writer(root), pytest.raises(WriterBusyError):
        _migrate(root, _unexpected, fingerprint, BackupMedia(), recipe())
    result = _migrate(root, lambda _: False, fingerprint, BackupMedia(), recipe())
    assert result.outcome == "declined"
    assert not (root / "backups").exists()
    with pytest.raises(StateError, match="Insufficient space"):
        _migrate(
            root,
            lambda _: True,
            fingerprint,
            BackupMedia(available=lambda _: 0),
            recipe(),
        )
    assert preview_source(root, capture) == before
    assert list((root / "backups").iterdir()) == []


def test_revision_change_during_confirmation_cancels_migration(tmp_path: Path) -> None:
    root = tmp_path / "state"
    initial = install(root)

    def approve(_: MigrationPreview) -> bool:
        with (
            writer(root) as owner,
            installation(root, owner) as tree,
            connection(tree.path, tree) as db,
            atomic(db, write=True),
        ):
            db.execute("UPDATE installation SET revision = revision + 1")
        return True

    with pytest.raises(StateError, match="changed after confirmation"):
        _migrate(root, approve, fingerprint, BackupMedia(), recipe())
    assert preview_source(root, capture).stamp.revision == initial.revision + 1
    assert not (root / "backups").exists()
