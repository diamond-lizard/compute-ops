#!/usr/bin/env python3
# Refuse bad backups and clean up or report failed staging with make pytest.
"""Remove only a provably owned stage; name anything else without deleting it."""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from restore_stage_fixtures import consistent
from restore_stage_site import destination, guarded
from restore_stage_support import Tampering, stage, stage_dir
from state_support import SECOND

from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.restore_stage_residue import Reserved, release
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_altered_backup_pin_is_refused_before_anything_is_reserved(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    (fx.backup / "known-hosts" / fx.slot).write_bytes(b"swapped")
    with (
        destination(tmp_path) as site,
        pytest.raises(SnapshotMismatchError, match="differ"),
    ):
        stage(site, fx)
    assert stage_dir(tmp_path / "dest") == []
    assert list(fx.scratch.iterdir()) == []


def test_failure_after_reservation_removes_the_stage_it_owns(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    with destination(tmp_path) as site, pytest.raises(StateError, match="Vast"):
        stage(site, fx, proof=SECOND)
    root = tmp_path / "dest"
    assert stage_dir(root) == []
    assert not (root / "active").exists()
    assert list(fx.scratch.iterdir()) == []


def test_stage_is_retained_and_reported_when_ownership_is_doubtful(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    with destination(tmp_path) as site, pytest.raises(RuntimeError) as caught:
        stage(site, fx, Tampering(None, None, None))
    root = tmp_path / "dest"
    (kept,) = stage_dir(root)
    assert (kept / "intruder").read_bytes() == b"x"
    assert any(str(kept) in note for note in caught.value.__notes__)
    assert not (root / "active").exists()


def test_stage_left_by_a_failed_reservation_is_named_never_deleted(
    tmp_path: Path,
) -> None:
    old, new = (f"stage-{uuid4().hex}" for _ in range(2))
    with destination(tmp_path) as site, guarded(site) as job:
        root = job.guard.root
        (root / old).mkdir(mode=0o700)
        held = Reserved(before=frozenset({old}))
        (root / new).mkdir(mode=0o700)
        failure = OSError("disk full")
        release(job, held, failure)
    notes = "\n".join(failure.__notes__)
    assert str(root / new) in notes
    assert str(root / old) not in notes
    assert sorted(p.name for p in stage_dir(root)) == sorted([old, new])
