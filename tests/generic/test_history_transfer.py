#!/usr/bin/env python3
# Verify preserved terms, retry evidence and release lookup with make pytest.
"""Moving an operation must not grant authority or lose late-arrival warnings."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from attempt_support import COMPUTE, EMPTY_PINS, FRESH
from cleanup_support import cleanup, interrupted
from deletion_support import DISK, LIVE, empty_ledger
from history_support import refused, transfer
from startup_support import startup
from state_support import ACCOUNT, observed

from compute_ops.core.state.database import snapshot, verify_integrity
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.history import archived_at
from compute_ops.core.state.history_eligibility import candidates
from compute_ops.core.state.removal import pending_disposal, retire_slot
from compute_ops.core.state.values import encode_amount

if TYPE_CHECKING:
    from pathlib import Path


def test_terminal_refusal_moves_once_and_stays_immutable(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    old = refused(ledger)
    first = observed(ledger.path)
    assert transfer(ledger, old.op_id) == 50
    after = observed(ledger.path)
    assert after.revision == first.revision + 1
    assert transfer(ledger, old.op_id, 60) == 50
    assert observed(ledger.path) == after
    with snapshot(ledger.path) as db:
        assert not candidates(db)
        assert archived_at(db, old.op_id) == 50
        assert not db.execute("SELECT 1 FROM attempt").fetchall()
        row = db.execute(
            "SELECT label, status, outcome_code, hourly_rate FROM history_attempt "
            "JOIN history_instance_terms USING (attempt_id) WHERE attempt_id = ?",
            (old.attempt_id,),
        ).fetchone()
        rate = encode_amount(COMPUTE.hourly_rate)
        assert row == (old.label, "abandoned", "refused", rate)
    with ledger.write() as db:
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            db.execute("DELETE FROM history_attempt")
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            db.execute("UPDATE history_operation SET archived_at = 88")


def test_linked_terms_readiness_and_cleanup_move_together(tmp_path: Path) -> None:
    run = startup(tmp_path, FRESH)
    run.ssh()
    run.pin()
    ledger, op_id = interrupted(run)
    for target in (LIVE, DISK):
        intent = cleanup(ledger, op_id, target)
        ledger.reply(ledger.charge(intent, target), Reply.DELETED)
    with snapshot(run.path) as db:
        assert not candidates(db)
        disposal = pending_disposal(db, LIVE.identity)
    assert disposal is not None
    with ledger.write() as db:
        retire_slot(db, ACCOUNT, disposal, EMPTY_PINS)
    transfer(ledger, op_id)
    with snapshot(run.path) as db:
        verify_integrity(db)
        row = db.execute(
            "SELECT v.requested_gb, i.attached_volume_id, r.ssh_at "
            "FROM history_instance_terms i JOIN history_readiness r USING (attempt_id) "
            "JOIN history_volume_terms v ON i.fresh_attempt_id = v.attempt_id",
        ).fetchone()
        assert row == (8, DISK.identity.native_id, 6)
        assert db.execute("SELECT count(*) FROM history_delete_try").fetchone() == (2,)
        assert not db.execute("SELECT 1 FROM deletion").fetchall()
