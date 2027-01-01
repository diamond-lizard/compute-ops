#!/usr/bin/env python3
# Refuse a backup this release cannot restore while a recovery is incomplete.
"""The gated installation is made by a real restoration and must not change."""

import json
from typing import TYPE_CHECKING

import pytest
from restore_install_scenes import gated
from restore_install_script import Script
from restore_install_support import gate, run
from restore_stage_fixtures import active_state, consistent
from restore_verify_support import MANIFEST

from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.state.schema import SCHEMA_VERSION

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    "update",
    [
        {"format_version": 0},
        {"format_version": 2},
        {"schema_version": SCHEMA_VERSION - 1},
        {"schema_version": SCHEMA_VERSION + 1},
    ],
)
def test_an_incompatible_backup_leaves_a_gated_installation_unchanged(
    tmp_path: Path, update: dict[str, int]
) -> None:
    fx = consistent(tmp_path)
    assert isinstance(gated(tmp_path, fx), Installed)
    root = tmp_path / "state"
    before = (gate(root), active_state(root, tmp_path / "before"))
    path = fx.backup / MANIFEST
    path.write_text(json.dumps({**json.loads(path.read_bytes()), **update}) + "\n")
    script = Script(root)
    result = run(tmp_path, fx, script)
    assert isinstance(result, Refused)
    assert result.kind is RefusalKind.INCOMPATIBLE_BACKUP
    (value,) = update.values()
    assert f"detected {value}" in result.reason
    assert script.asked == []
    assert (gate(root), active_state(root, tmp_path / "after")) == before
