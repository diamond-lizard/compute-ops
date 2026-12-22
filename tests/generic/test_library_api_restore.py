#!/usr/bin/env python3
# Check creating and restoring state through the library on real local storage.
"""The account proof, the answers and the wire are scripted; storage is real."""

from typing import TYPE_CHECKING

import pytest
from library_api_support import Declines, empty_account
from pin_support import fingerprints
from restore_install_scenes import WRONG, other
from restore_install_script import Script
from restore_install_support import gate
from restore_stage_fixtures import consistent
from state_support import ACCOUNT

from compute_ops.api_interaction import RestoreAnswers
from compute_ops.api_outcomes import (
    IncomingMismatch,
    IncomingUnverified,
    Restored,
    restore_exit,
)
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.maintenance import (
    DurableStorage,
    RecoveryPending,
    RestoreSource,
    bind_state,
    restore_state,
)
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from restore_verify_support import Fixture

    from compute_ops import VerifiedAccount
    from compute_ops.api_outcomes import RestoreResult


def restored(
    tmp_path: Path, fx: Fixture, proof: VerifiedAccount | None
) -> RestoreResult:
    root = tmp_path / "state"
    answers = RestoreAnswers(Script(root), Declines(), fingerprints)
    source = RestoreSource(fx.backup, fx.scratch)
    session = empty_account(root, proof)
    return restore_state(session, source, DurableStorage(tmp_path), answers)


def test_restore_installs_and_leaves_the_recovery_pending(tmp_path: Path) -> None:
    result = restored(tmp_path, consistent(tmp_path), ACCOUNT)
    assert isinstance(result, Restored)
    assert isinstance(result.recovery, RecoveryPending)
    assert restore_exit(result) == RecoveryPending.exit_status
    assert len(gate(tmp_path / "state")) == 1


@pytest.mark.parametrize(
    ("proof", "outcome"),
    [(None, IncomingUnverified), (WRONG, IncomingMismatch)],
    ids=["unproven", "other-account"],
)
def test_an_account_change_needs_proof_of_the_incoming_account(
    tmp_path: Path, proof: VerifiedAccount | None, outcome: type[object]
) -> None:
    fx = consistent(tmp_path)
    first = other(tmp_path)
    assert isinstance(restored(tmp_path, fx, proof), outcome)
    assert local_evidence(tmp_path / "state").observed == first


def test_binding_creates_state_only_for_a_proven_account(tmp_path: Path) -> None:
    durable = DurableStorage(tmp_path)
    unproven = tmp_path / "unproven"
    with pytest.raises(StateError):
        bind_state(empty_account(unproven, None), durable)
    assert not (unproven / "active").exists()
    root = tmp_path / "state"
    bind_state(empty_account(root, ACCOUNT), durable)
    first = local_evidence(root).observed
    bind_state(empty_account(root, ACCOUNT), durable)
    assert local_evidence(root).observed == first


def test_binding_refuses_a_durable_directory_not_above_the_state(
    tmp_path: Path,
) -> None:
    root = tmp_path / "state"
    elsewhere = DurableStorage(tmp_path / "elsewhere")
    with pytest.raises(StateError, match="above"):
        bind_state(empty_account(root, ACCOUNT), elsewhere)
    assert not root.exists()
