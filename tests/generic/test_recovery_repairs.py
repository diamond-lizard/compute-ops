#!/usr/bin/env python3
# Check interrupted local resolutions and independent pin provenance with make pytest.
"""Repair, reassessment, and successful provisioning are independent decisions."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, POLICY, identified, prepared
from deletion_support import LIVE, Ledger, empty_ledger
from recovery_support import assessment, install, resolution
from startup_support import startup
from state_support import ACCOUNT, new_id

from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.pin_evidence import PinFile, PinRequest
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.core.state.pins import pending_pin, usable_pin
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.recovery import require_recovery
from compute_ops.core.state.recovery_assessment import complete_recovery
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.retention import Retention, retain
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path


def test_interrupted_adoption_is_all_or_nothing(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with ledger.write() as db:
        sent = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    gate = install(ledger)
    live = identified(sent, "42", 101).observation
    decision = Retention(sent.attempt_id, live.target, (live,), confirmed=True)
    with connection(ledger.path, ledger.owner) as db:
        db.execute(
            "CREATE TEMP TRIGGER stop BEFORE INSERT ON restoration_action "
            "WHEN EXISTS (SELECT 1 FROM resource) "
            "BEGIN SELECT RAISE(ABORT, 'after recording'); END",
        )
        with pytest.raises(sqlite3.IntegrityError, match="after recording"):
            retain(db, gate.current, ACCOUNT, decision)
    with snapshot(ledger.path) as db:
        assert require_recovery(db) == gate
        assert unresolved(db) == (sent.attempt_id,)
        assert read_attempt(db, sent.attempt_id) == sent
        assert recorded(db, live.target.identity, LIVE.kind) is None
        assert not db.execute("SELECT 1 FROM pin_slot").fetchall()
    with connection(ledger.path, ledger.owner) as db:
        assert retain(db, gate.current, ACCOUNT, decision).slot == 1


def test_independent_pin_cannot_repair_historical_readiness(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    ledger = Ledger(run.path, run.owner)
    install(ledger)
    with snapshot(run.path) as db:
        before = readiness(db, run.attempt_id)
        assert pending_pin(db, run.target.slot) is None
        row = db.execute("SELECT attempt_id FROM retired_pin_write").fetchone()
        assert row == (run.attempt_id,)
    request = PinRequest(run.target, expected_fingerprint="verified")
    absent = PinFile(run.target, None)
    file = PinFile(run.target, "verified")
    with resolution(ledger, Action.PIN, LIVE) as db:
        pending = begin_pin(db, ACCOUNT, request, absent, 111)
    with resolution(ledger, Action.PIN, LIVE) as db:
        settle_pin(db, ACCOUNT, pending, file, 112)
    check = assessment(ledger)
    with (
        connection(run.path, run.owner) as db,
        pytest.raises(StateError, match="readiness"),
    ):
        complete_recovery(db, check, 114)
    with snapshot(run.path) as db:
        assert usable_pin(db, ACCOUNT, run.target, file)
        assert readiness(db, run.attempt_id) == before
        assert require_recovery(db).current == check.observed
