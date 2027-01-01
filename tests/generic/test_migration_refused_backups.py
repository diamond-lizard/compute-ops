#!/usr/bin/env python3
# Never start a migration whose backup fails verification, with make pytest.
"""The admitted source reader spoils the staged copy just before it reads it."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from backup_tamper_support import REFUSALS, Tamper
from installation_support import install
from migration_source_support import evidence_v2, fingerprint

from compute_ops.core.state.backup_media import BackupMedia
from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.migration import Recipe, _migrate
from compute_ops.core.state.migration_atomic import MigrationStep
from compute_ops.core.state.migration_source import preview_source
from compute_ops.core.state.schema import SCHEMA_VERSION, StateError

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.backup_snapshot_evidence import SnapshotEvidence


@pytest.mark.parametrize(("tamper", "message"), REFUSALS)
def test_a_backup_failing_verification_stops_the_migration(
    tmp_path: Path, tamper: Tamper, message: str
) -> None:
    root = tmp_path / "state"
    install(root)
    before = preview_source(root, capture)
    spoiled: list[str] = []
    applied: list[sqlite3.Connection] = []

    def read(db: sqlite3.Connection) -> SnapshotEvidence:
        path = Path(db.execute("PRAGMA database_list").fetchone()[2])
        if path.name == NAME:
            spoiled.append(path.parent.name)
            tamper(db)
        return capture(db)

    step = MigrationStep(
        SCHEMA_VERSION, SCHEMA_VERSION + 1, read, applied.append, evidence_v2
    )
    recipe = Recipe(step, "Change the catalog")
    with pytest.raises(StateError, match=message):
        _migrate(root, lambda _: True, fingerprint, BackupMedia(), recipe)
    (kept,) = (root / "backups").iterdir()
    assert kept.name.startswith(".backup-stage-")
    assert spoiled == [kept.name]
    assert applied == []
    assert preview_source(root, capture) == before
