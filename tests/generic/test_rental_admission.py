#!/usr/bin/env python3
# Verify exposure consent never overrides stronger rental gates with make pytest.
"""An inconclusive identified deletion is not an unidentified creation."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, MOUNT, POLICY
from cleanup_support import cleanup, interrupted, possible_instance
from deletion_support import DISK, LIVE, Ledger, empty_ledger
from exposure_support import SURVIVOR, UNKNOWN, rent, review
from startup_support import startup
from state_support import ACCOUNT, SECOND, new_id, observed, owned

from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.delete_intent import Consent, authorize_delete
from compute_ops.core.state.delete_results import reconcile_delete
from compute_ops.core.state.deletion_types import DeleteBudget, Presence
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.core.state.volume_risk import require_reusable
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path


def test_inconclusive_cleanup_allows_only_unrelated_spend(tmp_path: Path) -> None:
    ledger, op_id = interrupted(startup(tmp_path, FRESH))
    intent = cleanup(ledger, op_id, LIVE)
    ledger.charge(intent, LIVE)
    unknown = replace(LIVE, presence=Presence.UNKNOWN)
    with ledger.write() as db:
        reconcile_delete(owned(db), ACCOUNT, intent.delete_id, unknown, 40)
    before = ledger.read(intent)
    previous = observed(ledger.path)
    with pytest.raises(StateError, match="Acknowledge"):
        rent(ledger, None)
    with pytest.raises(StateError, match="targets"):
        rent(ledger, review(ledger, UNKNOWN))
    attach = replace(POLICY, attachment=replace(MOUNT, existing=DISK.identity))
    consent = review(ledger, UNKNOWN, SURVIVOR, policy=attach)
    with pytest.raises(StateError, match="reserved"):
        rent(ledger, consent, attach)
    assert observed(ledger.path) == previous
    sent = rent(ledger, review(ledger, UNKNOWN, SURVIVOR))
    assert sent.op_id != op_id
    assert ledger.read(intent) == before
    with snapshot(ledger.path) as db:
        assert cleanup_state(db, op_id).first is LIVE.kind
        with pytest.raises(StateError, match="reserved"):
            require_reusable(db, DISK.identity)


def test_unresolved_create_cannot_be_acknowledged_away(tmp_path: Path) -> None:
    ledger, pending = possible_instance(tmp_path)
    with pytest.raises(StateError, match="creation uncertainty"):
        rent(ledger, review(ledger, SURVIVOR))
    with snapshot(ledger.path) as db:
        assert unresolved(db) == (pending.attempt_id,)


def test_active_startup_is_not_an_acknowledgeable_charge(tmp_path: Path) -> None:
    run = startup(tmp_path)
    ledger = Ledger(run.path, run.owner)
    with pytest.raises(StateError, match="outstanding rental"):
        rent(ledger, review(ledger, UNKNOWN))


def test_other_provider_requires_its_own_matching_account(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    key = ResourceId(SECOND.provider, LIVE.identity.native_id)
    target = replace(LIVE, identity=key)
    consent = Consent(target, DeleteBudget(2, 30), confirmed=True)
    with change(ledger.path, ledger.owner, observed(ledger.path), SECOND) as db:
        authorize_delete(new_id(db), SECOND, consent, 10)
    accepted = review(ledger, replace(UNKNOWN, identity=key))
    with pytest.raises(StateError, match="verified account"):
        rent(ledger, accepted)
    wrong = replace(SECOND, account_id="x")
    with pytest.raises(StateError, match="mismatch"):
        rent(ledger, replace(accepted, other_accounts=(wrong,)))
    valid = replace(accepted, other_accounts=(SECOND,))
    assert rent(ledger, valid).provider == ACCOUNT.provider


def test_pre_intent_exposure_does_not_grant_deletion_authority(tmp_path: Path) -> None:
    ledger, op_id = interrupted(startup(tmp_path))
    with pytest.raises(StateError, match="Acknowledge"):
        rent(ledger, None)
    sent = rent(ledger, review(ledger, UNKNOWN))
    assert sent.op_id != op_id
    with snapshot(ledger.path) as db:
        assert not db.execute("SELECT 1 FROM deletion").fetchall()
        assert cleanup_state(db, op_id).first is LIVE.kind
