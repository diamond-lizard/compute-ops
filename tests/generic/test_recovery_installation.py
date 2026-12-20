#!/usr/bin/env python3
# Verify atomic restoration metadata and restart behavior with make pytest.
"""The installation gate belongs to a specific restore, not to its source snapshot."""

import sqlite3
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from deletion_support import DISK, empty_ledger
from recovery_support import install
from state_support import ACCOUNT, observed

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletions import deletion
from compute_ops.core.state.recovery import (
    AccountChange,
    RestoreReceipt,
    pending_recovery,
    require_recovery,
)
from compute_ops.core.state.restoration import stage_recovery
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_new_installation_even_for_same_snapshot(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    first = observed(ledger.path)
    old = install(ledger)
    assert old.current != first
    assert old.current.revision == first.revision
    new = install(ledger)
    assert new.snapshot_id == old.snapshot_id
    assert new.current != old.current
    with snapshot(ledger.path) as db:
        assert require_recovery(db) == new
        assert db.execute("SELECT count(*) FROM restoration").fetchone() == (2,)


def test_failure_after_retirement_rolls_back_installation(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(DISK)
    before = observed(ledger.path)
    with connection(ledger.path, ledger.owner) as db:
        db.execute(
            "CREATE TEMP TRIGGER interrupt AFTER UPDATE OF disposition ON operation "
            "WHEN EXISTS (SELECT 1 FROM deletion WHERE retired_at IS NOT NULL) "
            "BEGIN SELECT RAISE(ABORT, 'after retirement'); END",
        )
        with pytest.raises(sqlite3.IntegrityError, match="after retirement"):
            stage_recovery(db, before, RestoreReceipt("snapshot", 100))
    assert observed(ledger.path) == before
    with snapshot(ledger.path) as db:
        assert pending_recovery(db) is None
        assert deletion(db, intent.delete_id) == intent


def test_preserve_account_transition_and_inspection_gap(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    before = observed(ledger.path)
    transition = AccountChange("prior", ACCOUNT, 91)
    receipt = RestoreReceipt("snapshot", 100, "incomplete", 92, (transition,))
    wrong = replace(transition, incoming=replace(ACCOUNT, account_id="wrong"))
    with connection(ledger.path, ledger.owner) as db:
        with pytest.raises(StateError, match="mismatch"):
            stage_recovery(db, before, replace(receipt, changes=(wrong,)))
        stage_recovery(db, before, receipt)
    with snapshot(ledger.path) as db:
        gate = require_recovery(db)
        assert gate.inspection_gap == "incomplete"
        assert gate.progress_loss_ack_at == 92
        row = db.execute(
            "SELECT old_account, incoming_account, acknowledged_at FROM account_change",
        ).fetchone()
        assert row == ("prior", ACCOUNT.account_id, 91)
