#!/usr/bin/env python3
# Replace a managed tree whose database cannot be read.
"""Unknown outgoing exposure needs its own acknowledgement, then is recorded."""

from typing import TYPE_CHECKING

import pytest
from restore_install_scenes import gapped
from restore_install_script import YES, Script
from restore_install_support import gate, ident, run
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.install_kinds import Decision
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Declined
from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection
from compute_ops.core.state.installation_files import DATABASE

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("answer", [False, None])
def test_missing_database_needs_its_own_acknowledgement(
    tmp_path: Path, *, answer: bool | None
) -> None:
    fx = consistent(tmp_path)
    gapped(tmp_path)
    root = tmp_path / "state"
    script = Script(root, answers={**YES, Decision.UNCERTAINTY: answer})
    assert run(tmp_path, fx, script) == Declined(decision=Decision.UNCERTAINTY)
    assert script.asked == [Decision.UNCERTAINTY]
    assert (root / "active").is_dir()
    assert not (root / "active" / DATABASE).exists()
    (gap,) = script.previews[0].uncertainty
    assert (gap.section, gap.reason) == (GapSection.DATABASE, GapReason.MISSING)


def test_acknowledged_gap_is_recorded_with_the_restoration(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    first = gapped(tmp_path)
    root = tmp_path / "state"
    script = Script(root)
    result = run(tmp_path, fx, script)
    assert isinstance(result, Installed)
    assert script.asked == [Decision.UNCERTAINTY, Decision.RESTORE]
    recorded = result.receipt.inspection_gap
    assert recorded is not None
    assert "database:missing" in recorded
    assert gate(root)[0][2] == recorded
    assert ident(root) != first.installation_id
