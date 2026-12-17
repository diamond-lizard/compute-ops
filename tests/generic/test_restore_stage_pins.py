#!/usr/bin/env python3
# Carry eligible backed-up pins into a restore stage; keep every other one out.
"""Verbatim bytes with a matching record, firm exclusions and refused tampering."""

import hashlib
import stat
from typing import TYPE_CHECKING

import pytest
from pin_support import fingerprints
from restore_stage_fixtures import consistent
from restore_stage_support import destination, query, stage
from restore_verify_support import make, rewrite

from vast_engine.state.backup_snapshot_evidence import SnapshotMismatchError
from vast_engine.state.publication_abandon import abandon
from vast_engine.state.publication_context import Destination
from vast_engine.state.publication_stage import reserve
from vast_engine.state.restore_stage_check import verify_staged
from vast_engine.state.restore_stage_copy import copy_pins
from vast_engine.state.restore_verify import opened_backup

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.restore_stage_types import StagedRestore


def hosts(tmp_path: Path, staged: StagedRestore) -> Path:
    """Spell the staged known-hosts directory independently of the library."""
    return tmp_path / "dest" / staged.stage.name / "known-hosts"


def test_recorded_backed_up_key_is_staged_verbatim_with_its_row(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    original = (fx.backup / "known-hosts" / fx.slot).read_bytes()
    with destination(tmp_path) as job:
        staged = stage(job, fx)
    folder = hosts(tmp_path, staged)
    copy = folder / fx.slot
    assert [p.name for p in folder.iterdir()] == [fx.slot]
    assert copy.read_bytes() == original
    assert stat.S_IMODE(copy.stat().st_mode) == 0o600
    digest = hashlib.sha256(original).digest()
    assert staged.evidence.pins == ((fx.slot, len(original), digest),)
    assert staged.pins == ()
    row = query(tmp_path / "dest", staged, "SELECT slot, fingerprint FROM host_key")
    assert row == [(int(fx.slot, 16), fingerprints(copy)[0])]


def test_discrepant_pin_stays_out_even_when_its_bytes_match(tmp_path: Path) -> None:
    fx = make(tmp_path)  # a file with no recorded key at all
    assert [d.kind for d in fx.manifest.discrepancies] == ["unrecorded_file"]
    rewrite(fx, discrepancies=[])  # the database still contradicts the file
    with destination(tmp_path) as job:
        staged = stage(job, fx)
    assert list(hosts(tmp_path, staged).iterdir()) == []
    assert staged.evidence.pins == ()
    assert staged.pins == ((fx.slot, "discrepant"),)


@pytest.mark.parametrize("damage", ["bytes", "extra", "missing"])
def test_staged_pins_other_than_the_intended_set_are_refused(
    tmp_path: Path, damage: str
) -> None:
    fx = consistent(tmp_path)
    with destination(tmp_path) as job:
        staged = stage(job, fx)
        folder = hosts(tmp_path, staged)
        if damage == "bytes":
            (folder / fx.slot).write_bytes(b"swapped")
        elif damage == "extra":
            (folder / "0000000000000002").write_bytes(b"key SHA256:x\n")
            (folder / "0000000000000002").chmod(0o600)
        else:
            (folder / fx.slot).unlink()
        with pytest.raises(SnapshotMismatchError, match="preserved pin set"):
            verify_staged(job, staged.stage, staged.evidence)


def test_backup_pin_changed_after_verification_is_never_copied(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    path = fx.backup / "known-hosts" / fx.slot
    size = len(path.read_bytes())
    with destination(tmp_path) as job, opened_backup(fx.backup, fx.scratch) as opened:
        held = reserve(job, Destination(None, None, None))
        path.write_bytes(b"x" * size)
        with pytest.raises(SnapshotMismatchError, match="differ from the manifest"):
            copy_pins(job, held, opened.source, opened.pins)
        folder = job.guard.root / held.name / "known-hosts"
        assert list(folder.iterdir()) == []
        abandon(job, held.token, held.inode)
