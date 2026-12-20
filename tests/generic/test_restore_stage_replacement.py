#!/usr/bin/env python3
# Stage a restore beside an installed destination with make pytest.
"""The active installation keeps every name, byte and record while staging."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from restore_stage_fixtures import active_state, consistent
from restore_stage_site import destination, installed
from restore_stage_support import stage, stage_dir
from state_support import SECOND

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_replacement_staging_leaves_active_contents_unchanged(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "dest"
    first = install(root)
    before = active_state(root, tmp_path / "before")
    with destination(tmp_path) as site:
        staged = stage(site, fx, installed(site, first))
    assert active_state(root, tmp_path / "after") == before
    new = staged.evidence.stamp.installation_id
    assert new not in (first.installation_id, fx.manifest.installation_id)
    assert stage_dir(root) == [root / staged.stage.name]


def test_failed_replacement_staging_removes_its_stage_and_spares_active(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "dest"
    first = install(root)
    before = active_state(root, tmp_path / "before")
    with destination(tmp_path) as site, pytest.raises(StateError, match="Vast"):
        stage(site, fx, installed(site, first), SECOND)
    assert active_state(root, tmp_path / "after") == before
    assert stage_dir(root) == []


def test_replacement_staging_carries_the_eligible_pin_and_spares_active(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "dest"
    first = install(root)
    before = active_state(root, tmp_path / "before")
    with destination(tmp_path) as site:
        staged = stage(site, fx, installed(site, first))
    assert active_state(root, tmp_path / "after") == before
    folder = root / staged.stage.name / "known-hosts"
    assert [p.name for p in folder.iterdir()] == [fx.slot]
    assert [slot for slot, _, _ in staged.evidence.pins] == [fx.slot]
