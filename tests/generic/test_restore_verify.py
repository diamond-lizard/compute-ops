#!/usr/bin/env python3
# Verify real backups: success, total source nonmutation, pin evidence handling.
"""A declared capture gap is reported; a file missing or altered on disk is refused."""

from typing import TYPE_CHECKING

from restore_verify_support import Fixture, make, refuse, rewrite, tree

from compute_ops.core.state.backup_manifest_records import Discrepancy
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.restore_verify import verify_backup
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def _hosts(fx: Fixture) -> Path:
    return fx.backup / "known-hosts"


def test_verified_backup_leaves_source_and_scratch_untouched(tmp_path: Path) -> None:
    fx = make(tmp_path)
    before = tree(fx.backup)
    result = verify_backup(fx.backup, fx.scratch)
    assert result.manifest == fx.manifest
    assert [pin.slot for pin in result.pins] == [fx.slot]
    assert tree(fx.backup) == before
    assert sorted(p.name for p in fx.backup.iterdir()) == [
        "known-hosts",
        "manifest.json",
        "snapshot.sqlite3",
    ]
    assert list(fx.scratch.iterdir()) == []


def test_capture_discrepancy_is_evidence_not_a_refusal_or_trust(tmp_path: Path) -> None:
    fx = make(tmp_path)
    result = verify_backup(fx.backup, fx.scratch)
    assert [(d.slot, d.kind) for d in result.manifest.discrepancies] == [
        (fx.slot, "unrecorded_file")
    ]
    assert result.gaps == ()


def test_declared_pin_gap_without_a_file_is_reported(tmp_path: Path) -> None:
    fx = make(tmp_path)
    (_hosts(fx) / fx.slot).unlink()
    gap = Discrepancy(slot=fx.slot, kind="missing_file")
    rewrite(fx, pins=[], discrepancies=[gap])
    assert verify_backup(fx.backup, fx.scratch).gaps == (gap,)


def test_pin_missing_on_disk_is_refused_even_if_a_gap_is_declared(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    (_hosts(fx) / fx.slot).unlink()
    refuse(fx, SnapshotMismatchError, "names differ")
    rewrite(fx, discrepancies=[Discrepancy(slot=fx.slot, kind="missing_file")])
    refuse(fx, SnapshotMismatchError, "names differ")


def test_undeclared_pin_file_is_refused(tmp_path: Path) -> None:
    fx = make(tmp_path)
    extra = _hosts(fx) / "0000000000000002"
    extra.write_bytes(b"x")
    extra.chmod(0o600)
    refuse(fx, SnapshotMismatchError, "names differ")


def test_altered_pin_bytes_are_refused(tmp_path: Path) -> None:
    fx = make(tmp_path)
    pin = _hosts(fx) / fx.slot
    pin.write_bytes(b"A" * pin.stat().st_size)
    refuse(fx, SnapshotMismatchError, "differ from the manifest")


def test_non_canonical_pin_name_is_refused(tmp_path: Path) -> None:
    fx = make(tmp_path)
    odd = _hosts(fx) / "known_hosts.bak"
    odd.write_bytes(b"x")
    odd.chmod(0o600)
    error = refuse(fx, StateError, "Unexpected known-hosts entry")
    assert not isinstance(error, SnapshotMismatchError)
