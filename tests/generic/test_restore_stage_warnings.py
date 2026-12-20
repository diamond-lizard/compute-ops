#!/usr/bin/env python3
# Prove a capture warning vetoes only the known-hosts slot it names.
"""Staging conservatively excludes warned pins without discarding eligible pins."""

from typing import TYPE_CHECKING

from backup_pins_assess_support import GOOD, OTHER, TWO
from restore_stage_fixtures import consistent
from restore_stage_site import destination
from restore_stage_support import stage
from restore_verify_support import rewrite

from compute_ops.core.state.backup_manifest_records import Discrepancy

if TYPE_CHECKING:
    from pathlib import Path


def test_manifest_warning_alone_excludes_an_otherwise_eligible_pin(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    rewrite(fx, discrepancies=[Discrepancy(slot=fx.slot, kind="fingerprint_mismatch")])
    with destination(tmp_path) as site:
        staged = stage(site, fx)
    folder = tmp_path / "dest" / staged.stage.name / "known-hosts"
    assert list(folder.iterdir()) == []
    assert staged.evidence.pins == ()
    assert staged.pins == ((fx.slot, "discrepant"),)


def test_capture_warning_does_not_exclude_another_eligible_pin(tmp_path: Path) -> None:
    fx = consistent(tmp_path, additional=(TWO, OTHER))
    assert [(d.slot, d.kind) for d in fx.manifest.discrepancies] == [
        (TWO, "unrecorded_file")
    ]
    with destination(tmp_path) as site:
        staged = stage(site, fx)
    folder = tmp_path / "dest" / staged.stage.name / "known-hosts"
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == {fx.slot: GOOD}
    assert staged.pins == ((TWO, "discrepant"),)
