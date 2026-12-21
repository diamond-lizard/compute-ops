#!/usr/bin/env python3
# Every restoration is a new recovery; a changed source never installs.
"""Same backup twice, and a backup altered after consent, with equal exposure."""

import shutil
from typing import TYPE_CHECKING

from restore_install_scenes import gated, plain
from restore_install_script import Script, clock
from restore_install_support import Setup, gate, run
from restore_stage_fixtures import active_state, consistent

from compute_ops.core.recovery.install_kinds import Decision, Difference, RefusalKind
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Changed, Refused

if TYPE_CHECKING:
    from pathlib import Path


def test_the_same_backup_twice_records_two_distinct_recoveries(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    first = gated(tmp_path, fx)
    second = run(tmp_path, fx, Script(tmp_path / "state"), Setup(now=clock(5000)))
    assert isinstance(first, Installed)
    assert isinstance(second, Installed)
    assert first.receipt.snapshot_id == second.receipt.snapshot_id
    assert first.stamp.installation_id != second.stamp.installation_id
    assert (first.receipt.installed_at, second.receipt.installed_at) == (1000, 5001)
    assert gate(tmp_path / "state")[0][1] == 5001


def test_source_changed_after_consent_with_equal_exposure_still_refuses(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    plain(tmp_path)
    root = tmp_path / "state"
    before = active_state(root, tmp_path / "before")
    pin = fx.backup / "known-hosts" / fx.slot

    def alter() -> None:
        pin.chmod(0o600)
        pin.write_bytes(pin.read_bytes() + b"x")

    script = Script(root, hooks={Decision.RESTORE: alter})
    result = run(tmp_path, fx, script)
    assert isinstance(result, Refused)
    assert result.kind is RefusalKind.STAGING
    assert active_state(root, tmp_path / "after") == before
    assert list(root.glob("stage-*")) == []
    assert list(fx.scratch.iterdir()) == []


def test_consent_evidence_names_the_verified_directory(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    script = Script(tmp_path / "state")
    run(tmp_path, fx, script)
    info = fx.backup.stat()
    assert script.previews[0].source_identity == (info.st_dev, info.st_ino)


def test_identical_copy_swapped_in_after_consent_is_a_changed_source(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    plain(tmp_path)

    def swap() -> None:
        shutil.copytree(fx.backup, tmp_path / "copy")
        fx.backup.rename(tmp_path / "original")
        (tmp_path / "copy").rename(fx.backup)

    script = Script(tmp_path / "state", hooks={Decision.RESTORE: swap})
    result = run(tmp_path, fx, script)
    assert isinstance(result, Changed)
    assert result.difference is Difference.SOURCE
    assert list((tmp_path / "state").glob("stage-*")) == []
