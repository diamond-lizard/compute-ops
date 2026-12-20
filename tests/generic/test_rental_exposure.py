#!/usr/bin/env python3
# Exercise acknowledgement validity and exact exposure coverage with make pytest.
"""Revalidation compares identities and rates, not just the number of targets."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, POLICY
from deletion_support import DISK, LIVE, empty_ledger
from exposure_support import SURVIVOR, UNKNOWN, rent, review
from state_support import ACCOUNT, SECOND, observed, owned

from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.delete_results import reconcile_delete
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import Rate
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_mixed_exposure_needs_a_separate_complete_answer(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    pending = ledger.authorize(LIVE)
    ledger.charge(pending, LIVE)
    disk = ledger.authorize(DISK, 1)
    ledger.reply(ledger.charge(disk, DISK), Reply.REFUSED)
    accepted = review(ledger, UNKNOWN, SURVIVOR)
    before = observed(ledger.path)
    for invalid in (
        None,
        replace(accepted, acknowledged=None),
        review(ledger, UNKNOWN),
        review(ledger, UNKNOWN, replace(SURVIVOR, kind=LIVE.kind)),
        review(ledger, UNKNOWN, SURVIVOR, replace(UNKNOWN, rate=SURVIVOR.rate)),
    ):
        with pytest.raises(StateError):
            rent(ledger, invalid)
    assert observed(ledger.path) == before
    sent = rent(ledger, accepted)
    assert sent.quote == INSTANCE
    assert ledger.read(pending).in_flight
    assert ledger.read(disk).remaining == 0
    with ledger.write() as db:
        reject(db, ACCOUNT, sent.attempt_id, Rejection.REFUSED, 46)
    with pytest.raises(StateError, match="Stale"):
        rent(ledger, accepted)
    assert rent(ledger, review(ledger, UNKNOWN, SURVIVOR)).op_id != sent.op_id


def test_changed_risk_or_proposal_invalidates_the_answer(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(DISK, 1)
    ledger.reply(ledger.charge(intent, DISK), Reply.REFUSED)
    accepted = review(ledger, SURVIVOR)
    scope = accepted.current
    for changed in (
        replace(SURVIVOR, presence=Presence.UNKNOWN),
        replace(SURVIVOR, rate=None),
        replace(SURVIVOR, rate=Rate(Decimal(0), "USD", "GB-month")),
        replace(SURVIVOR, rate=Rate(Decimal("0.09"), "USD", "hour")),
    ):
        current = review(ledger, changed).current
        with pytest.raises(StateError, match="Acknowledge"):
            rent(ledger, replace(accepted, current=current))
    for wrong in (
        replace(scope, provider=SECOND.provider),
        replace(scope, account_id="other"),
        replace(scope, quote=replace(INSTANCE, handle="different")),
        replace(scope, policy=replace(POLICY, prefix="other")),
        replace(scope, observed=replace(scope.observed, installation_id="other")),
    ):
        with pytest.raises(StateError, match="Stale"):
            rent(ledger, replace(accepted, current=wrong, acknowledged=wrong))
    assert observed(ledger.path) == scope.observed


def test_live_pending_needs_recovery_but_gone_needs_no_answer(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    pending = ledger.authorize(LIVE)
    live = replace(UNKNOWN, presence=Presence.LIVE)
    with pytest.raises(StateError, match="Resume"):
        rent(ledger, review(ledger, live))
    gone = replace(LIVE, presence=Presence.ABSENT)
    with ledger.write() as db:
        reconcile_delete(owned(db), ACCOUNT, pending.delete_id, gone, 30)
    assert rent(ledger, None).quote == INSTANCE
