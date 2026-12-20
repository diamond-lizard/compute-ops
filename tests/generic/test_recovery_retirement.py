#!/usr/bin/env python3
# Protect historical charge and deletion evidence across installation with make pytest.
"""Retirement ends authority, not uncertainty or resource exposure."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from cleanup_support import cleanup, fresh_disk, possible_instance
from deletion_support import DISK, LIVE, empty_ledger
from recovery_support import assessment, install
from state_support import ACCOUNT, observed

from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletions import deletion, pending_for
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.recovery_assessment import complete_recovery
from compute_ops.core.state.recovery_progress import Action, Resolution, repair
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.settlement import release_attempt
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.core.state.volume_risk import require_reusable

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("state", ["unused", "sent", "exhausted"])
def test_retirement_never_refunds_or_cancels_a_try(tmp_path: Path, state: str) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(DISK, 1)
    if state != "unused":
        debit = ledger.charge(intent, DISK)
        if state == "exhausted":
            ledger.reply(debit, Reply.UNKNOWN)
    original = ledger.read(intent)
    install(ledger)
    check = assessment(ledger, "surviving-volume")
    with connection(ledger.path, ledger.owner) as db:
        complete_recovery(db, check, 110, acknowledged=check)
    with snapshot(ledger.path) as db:
        assert deletion(db, intent.delete_id) == replace(original, retired_at=100)
        assert pending_for(db, DISK) is None
    if state == "unused":
        with snapshot(ledger.path) as db:
            require_reusable(db, DISK.identity)
    else:
        with snapshot(ledger.path) as db, pytest.raises(StateError, match="deletion"):
            require_reusable(db, DISK.identity)
    with pytest.raises(StateError, match="installation"):
        ledger.charge(original, DISK)


def test_stranded_volume_needs_ack_not_cleanup(tmp_path: Path) -> None:
    ledger, volume = fresh_disk(tmp_path)
    install(ledger)
    clean = assessment(ledger)
    check = assessment(ledger, "surviving-volume")
    with connection(ledger.path, ledger.owner) as db:
        with pytest.raises(StateError, match="exposure"):
            complete_recovery(db, clean, 101)
        complete_recovery(db, check, 102, acknowledged=check)
    with pytest.raises(StateError, match="authority"):
        cleanup(ledger, volume.op_id, DISK)


def test_release_does_not_resume_the_linked_rental(tmp_path: Path) -> None:
    ledger, sent = possible_instance(tmp_path)
    gate = install(ledger)
    answer = Settlement(
        sent.attempt_id,
        LIVE.kind,
        sent.label,
        negative=True,
        decision=ReleaseReason.SETTLEMENT,
    )
    action = Resolution(
        action=Action.RELEASE, kind=LIVE.kind, attempt_id=sent.attempt_id, at=105
    )
    with (
        connection(ledger.path, ledger.owner) as db,
        repair(db, gate.current, ACCOUNT, action),
    ):
        release_attempt(db, ACCOUNT, answer, 105)
    with snapshot(ledger.path) as db:
        assert not unresolved(db)
        assert pending_recovery(db) is not None
        with pytest.raises(StateError, match="authority"):
            cleanup_state(db, sent.op_id)
    assert observed(ledger.path).revision == gate.current.revision + 1
