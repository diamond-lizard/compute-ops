#!/usr/bin/env python3
# Check the committed outcome of one trusted migration step and its refusals.
"""A step either lands whole at the next version or leaves the source unchanged."""

from typing import TYPE_CHECKING

import pytest
from history_support import refused
from migration_atomic_support import (
    adding_extra,
    committed,
    migrate,
    previewed,
    seeded,
    step_for,
)
from migration_source_support import EXTRA, VERSION, evidence_v2

from compute_ops.core.state.backup_snapshot_evidence import (
    SnapshotMismatchError,
    capture,
)
from compute_ops.core.state.migration_atomic import MigrationStep
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_step_lands_at_the_next_version_with_one_revision(tmp_path: Path) -> None:
    ledger = seeded(tmp_path)
    before = previewed(ledger)
    target = migrate(ledger)
    assert committed(ledger, evidence_v2) == target
    assert target.schema_version == VERSION
    assert target.application_id == before.application_id
    assert target.stamp.installation_id == before.stamp.installation_id
    assert target.stamp.revision == before.stamp.revision + 1
    assert target.bindings == before.bindings
    old = dict(before.table_digests)
    new = dict(target.table_digests)
    assert [name for name in new if name not in old] == [EXTRA]
    changed = {name for name in old if old[name] != new[name]}
    assert changed == {"installation"}


def test_stale_preview_changes_nothing(tmp_path: Path) -> None:
    ledger = seeded(tmp_path)
    stale = previewed(ledger)
    refused(ledger)
    current = previewed(ledger)
    assert current.stamp.revision > stale.stamp.revision
    with pytest.raises(SnapshotMismatchError):
        migrate(ledger, confirmed=stale)
    assert committed(ledger, capture) == current


def test_step_must_start_at_the_previewed_version(tmp_path: Path) -> None:
    ledger = seeded(tmp_path)
    before = previewed(ledger)
    with pytest.raises(StateError, match="previewed schema version"):
        migrate(ledger, step=step_for(adding_extra, source=VERSION))
    assert committed(ledger, capture) == before


def test_step_cannot_skip_versions() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        MigrationStep(1, 3, capture, adding_extra, evidence_v2)
