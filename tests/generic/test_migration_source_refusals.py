#!/usr/bin/env python3
# Check that unadmitted schemas and unusable names create nothing under the root.
"""Refusals happen before the backups directory or any stage exists."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from migration_source_support import evidence_v2, fingerprint, upgrade

from compute_ops.core.state.migration_source import (
    MigrationRequest,
    backup_source,
    preview_source,
)
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_unadmitted_schema_is_refused_by_preview_and_backup(tmp_path: Path) -> None:
    root = tmp_path / "source"
    first = install(root)
    upgrade(root)
    preview = preview_source(root, evidence_v2)
    assert preview.stamp == first
    other = tmp_path / "other"
    install(other)
    with pytest.raises(StateError, match="admitted"):
        preview_source(other, evidence_v2)
    with pytest.raises(StateError, match="admitted"):
        backup_source(other, fingerprint, MigrationRequest(evidence_v2, preview, "x"))
    assert not (other / "backups").exists()


def test_chosen_name_must_be_one_free_component(tmp_path: Path) -> None:
    root = tmp_path / "source"
    install(root)
    upgrade(root)
    preview = preview_source(root, evidence_v2)
    with pytest.raises(StateError, match="one backup name"):
        backup_source(root, fingerprint, MigrationRequest(evidence_v2, preview, "a/b"))
    assert not (root / "backups").exists()
    taken = root / "backups" / "taken"
    taken.parent.mkdir(mode=0o700)
    taken.mkdir(mode=0o700)
    request = MigrationRequest(evidence_v2, preview, "taken")
    with pytest.raises(StateError, match="already exists"):
        backup_source(root, fingerprint, request)
    assert list(taken.iterdir()) == []
    assert [p.name for p in (root / "backups").iterdir()] == ["taken"]
