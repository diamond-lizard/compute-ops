#!/usr/bin/env python3
# Check the upgrade from version 1 and the sightings it derives from evidence.
"""Version 1 databases are current ones without the added objects and header."""

import hashlib
from typing import TYPE_CHECKING

import pytest
from destroy_support import site
from pin_support import fingerprints
from sighting_archive_support import ARCHIVED
from sighting_evidence_support import EVIDENCE
from sighting_support import downgrade, seen_instance, sightings, stored, unseen
from state_fixtures import viewed

from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.migration_source import (
    migration_snapshot,
    preview_source,
)
from compute_ops.core.state.schema import V1_CATALOG, StateError
from compute_ops.core.state.sighting_migration import read_v1
from compute_ops.maintenance import migrate_state

if TYPE_CHECKING:
    from pathlib import Path

    from sighting_evidence_support import Build

    from compute_ops.maintenance import MigrationPreview

# SHA-256 over the sorted schema statements of a database that the version 1
# release creates, joined by NUL characters.
V1_DIGEST = "9be0c5261c3ef2f5690aeae8c3843858f37d85b769d363868fd9c9e9dcaec5af"


def test_the_admitted_source_is_exactly_the_version_1_catalog() -> None:
    joined = "\x00".join(sorted(V1_CATALOG))
    assert hashlib.sha256(joined.encode()).hexdigest() == V1_DIGEST


def test_an_upgrade_without_evidence_leaves_the_instance_unseen(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    seen_instance(place)
    root = place.bound.root
    downgrade(root / "active" / DATABASE)
    with pytest.raises(StateError, match="Older state schema 1 < 2"):
        preview_source(root, capture)
    before = preview_source(root, read_v1)
    shown: list[MigrationPreview] = []

    def approve(plan: MigrationPreview) -> bool:
        shown.append(plan)
        return True

    result = migrate_state(root, approve, fingerprints)
    assert result.outcome == "migrated"
    assert (shown[0].source_version, shown[0].target_version) == (1, 2)
    assert "never seen" in shown[0].changes
    assert result.backup is not None
    with migration_snapshot(result.backup / NAME, read_v1) as saved:
        assert saved.evidence == before
    assert (sightings(root), unseen(root)) == ([], ["9"])


@pytest.mark.parametrize("build", [*EVIDENCE, *ARCHIVED])
def test_existing_evidence_of_a_provider_read_is_copied(
    tmp_path: Path, build: Build
) -> None:
    place = build(tmp_path)
    root = place.bound.root
    downgrade(root / "active" / DATABASE)
    assert migrate_state(root, lambda _: True, fingerprints).outcome == "migrated"
    with viewed(root) as db:
        copied = stored(db) + stored(db, "history_")
    assert [native for _, native in copied] == ["9"]
    assert unseen(root) == []
