#!/usr/bin/env python3
# Check the supported migration call on absent, current and newer state.
"""State is real and local; absent, current and newer state is never changed."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from migration_source_support import fingerprint, upgrade

from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.migration_source import preview_source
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


def test_a_newer_schema_is_refused_without_a_backup(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    upgrade(root)
    with pytest.raises(StateError, match="No supported migration"):
        migrate_state(root, unasked, fingerprint)
    assert not (root / "backups").exists()
