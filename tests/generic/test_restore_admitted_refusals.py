#!/usr/bin/env python3
# Refuse a wrong admission before anything is read or reserved with make pytest.
"""A stale or foreign identity never reaches the reader or the namespace."""

from typing import TYPE_CHECKING

import pytest
from pin_support import fingerprints
from restore_admitted_stage import Offer, stage_admitted
from restore_stage_fixtures import consistent
from restore_stage_site import destination
from restore_stage_support import stage_dir
from state_support import ACCOUNT

from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.restore_snapshot_identity import Admission

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount


@pytest.mark.parametrize(
    ("admission", "snapshot_id", "proof"),
    [
        (Admission("0" * 64), None, None),
        (None, "another snapshot", None),
        (Admission("0" * 64), None, ACCOUNT),
    ],
)
def test_wrong_identity_is_refused_before_the_reader_or_any_stage(
    tmp_path: Path,
    admission: Admission | None,
    snapshot_id: str | None,
    proof: VerifiedAccount | None,
) -> None:
    fx = consistent(tmp_path)
    seen: list[Path] = []

    def reader(path: Path) -> tuple[str, ...]:
        seen.append(path)
        return fingerprints(path)

    offer = Offer(admission, snapshot_id, proof, reader=reader)
    with destination(tmp_path) as site, pytest.raises(SnapshotMismatchError):
        stage_admitted(site, fx, offer=offer)
    assert seen == []
    assert stage_dir(tmp_path / "dest") == []
    assert list(fx.scratch.iterdir()) == []
