#!/usr/bin/env python3
# Test deletion authority and per-target accounting with make pytest.
"""No debit can precede consent, change the target or reset a previous budget."""

import sqlite3
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from deletion_support import DISK, LIVE, empty_ledger
from state_support import ACCOUNT, SECOND, new_id, observed, owned

from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent, authorize_delete
from compute_ops.core.state.delete_results import record_reply
from compute_ops.core.state.delete_tries import charge_try
from compute_ops.core.state.deletion_types import DeleteBudget, DeleteOutcome, Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_no_authority_without_confirmation_and_live_evidence(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    first = observed(ledger.path)
    consent = Consent(LIVE, DeleteBudget(2, 30), confirmed=True)
    for denied in (
        replace(consent, confirmed=False),
        replace(consent, target=replace(LIVE, presence=Presence.UNKNOWN)),
        replace(consent, target=replace(LIVE, presence=Presence.ABSENT)),
    ):
        with pytest.raises(StateError, match="confirmation"), ledger.write() as db:
            authorize_delete(new_id(db), ACCOUNT, denied, 1)
    assert observed(ledger.path) == first


def test_intent_and_debit_must_commit_before_next_step(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with ledger.write() as db:
        consent = Consent(LIVE, DeleteBudget(2, 30), confirmed=True)
        intent = authorize_delete(new_id(db), ACCOUNT, consent, 1)
        with pytest.raises(StateError, match="committed"):
            charge_try(owned(db), ACCOUNT, intent, LIVE, 2)
    with ledger.write() as db:
        debit = charge_try(owned(db), ACCOUNT, intent, LIVE, 3)
        with pytest.raises(StateError, match="committed"):
            record_reply(owned(db), ACCOUNT, debit, DeleteReport(Reply.DELETED), 4)
    assert ledger.read(intent).in_flight
    with ledger.write() as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM delete_try")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE deletion SET max_tries = 10")
    assert ledger.read(intent).remaining == 1


def test_consent_is_scoped_and_cannot_be_rebudgeted(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(LIVE)
    with pytest.raises(StateError, match="original budget"):
        ledger.authorize(LIVE, 9)
    for wrong in (
        replace(LIVE, kind=ResourceKind.VOLUME),
        replace(LIVE, identity=ResourceId(SECOND.provider, LIVE.identity.native_id)),
        replace(LIVE, identity=ResourceId(ACCOUNT.provider, "9")),
        replace(LIVE, presence=Presence.UNKNOWN),
        replace(LIVE, presence=Presence.ABSENT),
    ):
        with pytest.raises(StateError):
            ledger.charge(intent, wrong)
    assert ledger.read(intent) == intent


def test_three_failed_requests_stop_until_fresh_consent(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(DISK)
    for ordinal in (1, 2, 3):
        debit = ledger.charge(ledger.read(intent), DISK)
        assert debit.ordinal == ordinal
        ledger.reply(debit, Reply.REFUSED)
    spent = ledger.read(intent)
    assert spent.outcome is DeleteOutcome.EXHAUSTED
    assert spent.remaining == 0
    with pytest.raises(StateError, match="pending"):
        ledger.charge(spent, DISK)
    fresh = ledger.authorize(DISK, 1)
    assert fresh.op_id != intent.op_id
    assert fresh.remaining == 1
    assert ledger.read(intent) == spent
