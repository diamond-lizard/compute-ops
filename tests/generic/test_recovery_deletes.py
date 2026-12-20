#!/usr/bin/env python3
# Test new consent and bounded recovery-era retries with make pytest.
"""A new operation cannot draw on restored authority or refund a crashed dispatch."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from deletion_support import DISK, LIVE, empty_ledger
from recovery_support import assessment, install, resolution
from state_support import ACCOUNT, new_id, observed, owned

from compute_ops.core.state.connections import connection
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent, authorize_delete
from compute_ops.core.state.delete_results import reconcile_delete, record_reply
from compute_ops.core.state.delete_tries import charge_try
from compute_ops.core.state.deletion_types import DeleteBudget, TargetCheck
from compute_ops.core.state.deletions import deletion
from compute_ops.core.state.operation_ids import RecoveryApproval
from compute_ops.core.state.recovery import require_recovery
from compute_ops.core.state.recovery_assessment import complete_recovery
from compute_ops.core.state.recovery_delete import reauthorize
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("target", [LIVE, DISK])
def test_recovery_dispatch_and_resumption_require_interactive_approval(
    tmp_path: Path,
    target: TargetCheck,
) -> None:
    ledger = empty_ledger(tmp_path)
    gate = install(ledger)
    advance = Consent(target, DeleteBudget(2, 30), confirmed=True)
    with (
        pytest.raises(StateError, match="interactive"),
        resolution(ledger, Action.AUTHORIZE, target) as db,
    ):
        authorize_delete(new_id(db), ACCOUNT, advance, 101)
    live = replace(target, interactive_at=gate.current)
    with resolution(ledger, Action.AUTHORIZE, target) as db:
        approval = replace(advance, target=live)
        initial = authorize_delete(new_id(db), ACCOUNT, approval, 102)
    original = RecoveryApproval(initial.delete_id, gate.current)
    with resolution(ledger, Action.CHARGE, target) as db:
        active = replace(owned(db), approval=original)
        charge_try(active, ACCOUNT, initial, live, 103)
    check = assessment(ledger)
    with connection(ledger.path, ledger.owner) as db:
        with pytest.raises(StateError, match="Unfinished"):
            complete_recovery(db, check, 104)
        assert require_recovery(db).current == check.observed
    with resolution(ledger, Action.OUTCOME, target) as db:
        reconcile_delete(owned(db), ACCOUNT, initial.delete_id, target, 105)
        remaining = deletion(db, initial.delete_id)
    assert remaining.remaining == 1
    for expired in (target, live):
        with (
            pytest.raises(StateError, match=r"consent|Stale"),
            resolution(ledger, Action.CHARGE, target) as db,
        ):
            charge_try(
                replace(owned(db), approval=original),
                ACCOUNT,
                remaining,
                expired,
                106,
            )
    preview = observed(ledger.path)
    refreshed = replace(target, interactive_at=preview)
    with resolution(ledger, Action.REAUTHORIZE, target) as db:
        reauthorize(db, ACCOUNT, remaining, refreshed, 107)
    with resolution(ledger, Action.CHARGE, target) as db:
        fresh = RecoveryApproval(remaining.delete_id, preview)
        active = replace(owned(db), approval=fresh)
        debit = charge_try(active, ACCOUNT, remaining, refreshed, 108)
    assert debit.ordinal == 2
    with resolution(ledger, Action.OUTCOME, target) as db:
        record_reply(owned(db), ACCOUNT, debit, DeleteReport(Reply.DELETED), 109)
    with connection(ledger.path, ledger.owner) as db:
        current = require_recovery(db)
        assert current.current.revision == 7
        rows = db.execute(
            "SELECT action FROM restoration_action ORDER BY revision",
        ).fetchall()
        assert [row[0] for row in rows] == [
            "authorize",
            "charge",
            "outcome",
            "reauthorize",
            "charge",
            "outcome",
        ]
