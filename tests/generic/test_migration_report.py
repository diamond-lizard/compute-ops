#!/usr/bin/env python3
# Report the verified backup path after success and after a later failure.
"""SQLite failures leave the boundary as StateError with the cause attached."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from migration_atomic_support import adding_extra
from migration_source_support import fingerprint
from migration_workflow_support import recipe

from compute_ops.core.state.backup_media import BackupMedia
from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.migration import _migrate
from compute_ops.core.state.migration_source import migration_snapshot, preview_source
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.state.migration_preview import MigrationPreview

type Transform = Callable[[sqlite3.Connection], None]

_BLOCK = (
    "CREATE TRIGGER blocked BEFORE UPDATE ON installation "
    "BEGIN SELECT RAISE(ABORT, 'blocked'); END"
)


def _blocks_revision(db: sqlite3.Connection) -> None:
    adding_extra(db)
    db.execute(_BLOCK)


def _fails(_: sqlite3.Connection) -> None:
    message = "Migration transform failed"
    raise StateError(message)


def test_success_reports_the_published_verified_backup(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    before = preview_source(root, capture)
    result = _migrate(root, lambda _: True, fingerprint, BackupMedia(), recipe())
    (published,) = (root / "backups").iterdir()
    assert result.backup == published
    with migration_snapshot(published / NAME, capture) as saved:
        assert saved.evidence == before


@pytest.mark.parametrize(
    ("transform", "cause"), [(_fails, StateError), (_blocks_revision, sqlite3.Error)]
)
def test_failure_names_backup_and_keeps_cause(
    tmp_path: Path, transform: Transform, cause: type[Exception]
) -> None:
    root = tmp_path / "state"
    install(root)
    before = preview_source(root, capture)
    seen: list[MigrationPreview] = []

    def approve(plan: MigrationPreview) -> bool:
        seen.append(plan)
        return True

    with pytest.raises(StateError) as failure:
        _migrate(root, approve, fingerprint, BackupMedia(), recipe(transform))
    (published,) = (root / "backups").iterdir()
    assert published == seen[0].backup
    assert str(published) in str(failure.value)
    assert isinstance(failure.value.__cause__, cause)
    assert preview_source(root, capture) == before
    with migration_snapshot(published / NAME, capture) as saved:
        assert saved.evidence == before
