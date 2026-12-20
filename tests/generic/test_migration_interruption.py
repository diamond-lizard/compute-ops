#!/usr/bin/env python3
# Kill a real migration mid-transaction and replace an installation during consent.
"""Only a confirmed pause followed by SIGKILL counts as an interruption."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from migration_process_support import migrate_and_pause
from migration_source_support import evidence_v2, fingerprint
from migration_workflow_support import recipe
from publication_process import kill_child

from compute_ops.core.state.backup_media import BackupMedia
from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.migration import _migrate
from compute_ops.core.state.migration_source import migration_snapshot, preview_source
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.migration_preview import MigrationPreview


def test_sigkill_mid_transaction_keeps_source_and_backup(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    before = preview_source(root, capture)
    kill_child(migrate_and_pause, root, "transforming", None)
    assert preview_source(root, capture) == before
    (backup,) = (root / "backups").iterdir()
    with migration_snapshot(backup / NAME, capture) as saved:
        assert saved.evidence == before
    result = _migrate(root, lambda _: True, fingerprint, BackupMedia(), recipe())
    assert result.outcome == "migrated"
    assert len(list((root / "backups").iterdir())) == 2
    after = preview_source(root, evidence_v2)
    assert after.stamp.revision == before.stamp.revision + 1


def test_same_revision_replacement_during_consent_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "state"
    other = tmp_path / "other"
    install(root)
    install(other)
    original = preview_source(root, capture)
    replacement = preview_source(other, capture)
    assert replacement.stamp.revision == original.stamp.revision
    assert replacement.stamp.installation_id != original.stamp.installation_id

    def approve(_: MigrationPreview) -> bool:
        root.rename(tmp_path / "parked")
        other.rename(root)
        return True

    with pytest.raises(StateError, match="changed after confirmation"):
        _migrate(root, approve, fingerprint, BackupMedia(), recipe())
    assert preview_source(root, capture) == replacement
    assert not (root / "backups").exists()
    assert preview_source(tmp_path / "parked", capture) == original
