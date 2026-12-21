#!/usr/bin/env python3
# Admit a verified backup instead of an account proof with make pytest.
"""The approved identity must equal the manifest actually verified."""

import re
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from pin_support import fingerprints
from restore_admitted_stage import Offer, stage_admitted
from restore_stage_fixtures import consistent
from restore_stage_site import destination
from restore_stage_support import RECEIPT, query, stage_dir
from state_support import ACCOUNT

from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.recovery import AccountChange
from compute_ops.core.state.restore_snapshot_identity import (
    Admission,
    snapshot_identity,
)
from compute_ops.core.state.restore_stage import RestoreRequest
from compute_ops.core.state.restore_verify import verify_backup
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_identity_is_canonical_and_follows_every_recorded_fact(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    identity = snapshot_identity(fx.manifest)
    assert re.fullmatch("[0-9a-f]{64}", identity)
    assert identity == snapshot_identity(fx.manifest)
    assert Admission.of(verify_backup(fx.backup, fx.scratch)).identity == identity
    manifest = fx.manifest
    other = (
        manifest.model_copy(update={"revision": manifest.revision + 1}),
        manifest.model_copy(update={"database_size": manifest.database_size + 1}),
        manifest.model_copy(update={"pins": []}),
    )
    assert all(snapshot_identity(changed) != identity for changed in other)


def test_request_with_neither_proof_nor_admission_is_refused() -> None:
    where = Destination(None, None, None)
    with pytest.raises(StateError, match="admitted"):
        RestoreRequest(None, RECEIPT, where, fingerprints)


def test_admitted_snapshot_stages_with_a_declared_account_change(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    change = AccountChange("older:owner", ACCOUNT, 101)
    with destination(tmp_path) as site:
        staged = stage_admitted(site, fx, offer=Offer(changes=(change,)))
    assert staged.recovery.snapshot_id == snapshot_identity(fx.manifest)
    rows = query(tmp_path / "dest", staged, "SELECT old_account FROM account_change")
    assert rows == [("older:owner",)]


def test_declared_change_must_match_the_copied_binding(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    wrong = AccountChange("older:owner", replace(ACCOUNT, account_id="wrong"), 101)
    with destination(tmp_path) as site, pytest.raises(StateError, match="mismatch"):
        stage_admitted(site, fx, offer=Offer(changes=(wrong,)))
    assert stage_dir(tmp_path / "dest") == []
