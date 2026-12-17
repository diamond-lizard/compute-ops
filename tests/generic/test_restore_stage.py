#!/usr/bin/env python3
# Stage verified backups privately; no pin file ever becomes trust.
"""Fresh identity, retired authority, recovery gate and pin evidence reporting."""

from typing import TYPE_CHECKING

from restore_stage_fixtures import consistent
from restore_stage_support import RECEIPT, destination, query, stage, stage_dir
from restore_verify_support import make, tree

if TYPE_CHECKING:
    from pathlib import Path

LIVE = "SELECT count(*) FROM operation WHERE disposition IN ('open', 'unresolved')"
RETIRED = "SELECT count(*) FROM operation WHERE disposition = 'retired'"
LIVE_DELETES = "SELECT count(*) FROM deletion WHERE retired_at IS NULL"


def test_staging_leaves_backup_and_active_name_alone(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    before = tree(fx.backup)
    with destination(tmp_path) as job:
        staged = stage(job, fx)
    root = tmp_path / "dest"
    assert not (root / "active").exists()
    assert stage_dir(root) == [root / staged.stage.name]
    assert tree(fx.backup) == before
    assert list(fx.scratch.iterdir()) == []


def test_fresh_identity_gate_and_retired_authority_without_prior_installation(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    with destination(tmp_path) as job:
        staged = stage(job, fx)
    root = tmp_path / "dest"
    new = staged.evidence.stamp
    assert new.installation_id != fx.manifest.installation_id
    assert new.revision == 1
    assert staged.recovery.current == new
    assert staged.recovery.snapshot_id == RECEIPT.snapshot_id
    ident = query(root, staged, "SELECT installation_id, revision FROM installation")
    assert ident == [(new.installation_id, 1)]
    gate = query(root, staged, "SELECT snapshot_id FROM pending_recovery")
    assert gate == [(RECEIPT.snapshot_id,)]
    assert query(root, staged, LIVE) == [(0,)]
    assert query(root, staged, RETIRED) != [(0,)]
    assert query(root, staged, LIVE_DELETES) == [(0,)]


def test_consistent_pin_is_reported_unproven_and_not_installed(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    with destination(tmp_path) as job:
        staged = stage(job, fx)
    folder = tmp_path / "dest" / staged.stage.name / "known-hosts"
    assert list(folder.iterdir()) == []
    assert staged.pins == ((fx.slot, "unproven"),)
    # The recorded key stays as evidence; without a file it is not trust.
    assert query(tmp_path / "dest", staged, "SELECT count(*) FROM host_key") == [(1,)]


def test_pin_with_capture_time_discrepancy_is_reported_discrepant(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)  # its pin file has no recorded key: an unrecorded file
    assert [d.kind for d in fx.manifest.discrepancies] == ["unrecorded_file"]
    with destination(tmp_path) as job:
        staged = stage(job, fx)
    folder = tmp_path / "dest" / staged.stage.name / "known-hosts"
    assert list(folder.iterdir()) == []
    assert staged.pins == ((fx.slot, "discrepant"),)
    assert staged.discrepancies == tuple(fx.manifest.discrepancies)
