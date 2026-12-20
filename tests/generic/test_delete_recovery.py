#!/usr/bin/env python3
# Test interruption and listing evidence with make pytest.
"""No replacement authority or silent retry after an uncertain dispatch."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from deletion_support import DISK, LIVE, empty_ledger
from state_support import ACCOUNT, observed, owned

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.delete_results import reconcile_delete
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.core.state.deletions import pending_for
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_crash_after_only_debit_does_not_refund_it(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(LIVE, 1)
    ledger.charge(intent, LIVE)
    before = observed(ledger.path)
    unknown = replace(LIVE, presence=Presence.UNKNOWN)
    with ledger.write() as db:
        reconcile_delete(owned(db), ACCOUNT, intent.delete_id, unknown, 21)
    assert observed(ledger.path) == before
    with ledger.write() as db:
        reconcile_delete(owned(db), ACCOUNT, intent.delete_id, LIVE, 22)
    assert ledger.read(intent).outcome is DeleteOutcome.EXHAUSTED
    with snapshot(ledger.path) as db:
        assert pending_for(db, LIVE) is None
        sql = "SELECT outcome, effect_resolved_at FROM delete_try"
        row = db.execute(sql).fetchone()
        assert row == ("uncertain", None)


def test_only_remaining_tries_survive_reopen(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(DISK, 2)
    first = ledger.charge(intent, DISK)
    with pytest.raises(StateError, match="reconcile"):
        ledger.charge(ledger.read(intent), DISK)
    with ledger.write() as db:
        reconcile_delete(owned(db), ACCOUNT, intent.delete_id, DISK, 21)
    with snapshot(ledger.path) as db:
        pending = pending_for(db, DISK)
    assert pending is not None
    assert pending.budget.wait_s == 30
    assert pending.remaining == 1
    second = ledger.charge(pending, DISK)
    assert second.ordinal == 2
    with pytest.raises(StateError, match="current deletion try"):
        ledger.reply(first, Reply.DELETED)
    ledger.reply(second, Reply.DELETED)
    after = observed(ledger.path)
    ledger.reply(second, Reply.DELETED)
    assert observed(ledger.path) == after
    assert ledger.read(intent).outcome is DeleteOutcome.DELETED


@pytest.mark.parametrize("presence", [None, Presence.UNKNOWN, Presence.LIVE])
def test_not_found_alone_does_not_confirm_success(
    tmp_path: Path,
    presence: Presence | None,
) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(LIVE, 2)
    first = ledger.charge(intent, LIVE)
    listing = replace(LIVE, presence=presence) if presence else None
    ledger.reply(first, Reply.NOT_FOUND, listing)
    pending = ledger.read(intent)
    assert pending.outcome is DeleteOutcome.PENDING
    second = ledger.charge(pending, LIVE)
    with pytest.raises(StateError, match="target"):
        ledger.reply(second, Reply.NOT_FOUND, replace(DISK, presence=Presence.ABSENT))
    ledger.reply(second, Reply.NOT_FOUND, replace(LIVE, presence=Presence.ABSENT))
    assert ledger.read(intent).outcome is DeleteOutcome.DELETED


def test_installation_replacement_invalidates_consent(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(LIVE)
    with connection(ledger.path, ledger.owner) as db:
        db.execute("UPDATE installation SET installation_id = ?", (uuid4().hex,))
    with pytest.raises(StateError, match="installation"):
        ledger.charge(intent, LIVE)
    assert ledger.read(intent).spent == 0
