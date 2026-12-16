#!/usr/bin/env python3
# Check resource-first confirmation and crash rollback with make pytest.
"""A recorded creation establishes neither readiness nor permission to replay."""

import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest
from attempt_support import FRESH, INSTANCE, POLICY, VOLUME, identified, prepared
from state_support import ACCOUNT, new_id, observed, staged

from vast_engine.state.attempts import Attempt, AttemptStatus, read_attempt
from vast_engine.state.confirmation import confirm, record_result
from vast_engine.state.database import change, snapshot
from vast_engine.state.dispatch import record_dispatch, start_rental
from vast_engine.state.operation_ids import OperationIds
from vast_engine.state.resources import Provenance, recorded
from vast_engine.state.schema import StateError
from vast_engine.state.unresolved_attempts import unresolved


def interrupt_confirmation(db: sqlite3.Connection, sent: Attempt) -> None:
    """Raise from SQLite only after inserting the resource but before confirmation."""
    db.execute(
        "CREATE TEMP TRIGGER interrupt BEFORE UPDATE OF status ON attempt "
        "WHEN NEW.status = 'confirmed' AND EXISTS (SELECT 1 FROM resource) "
        "BEGIN SELECT RAISE(ABORT, 'after insert'); END",
    )
    confirm(db, ACCOUNT, identified(sent, "1", 2))


def test_confirmation_failure_rolls_back_resource_and_slot(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        sent = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    current = observed(path)
    with (
        pytest.raises(sqlite3.IntegrityError, match="after insert"),
        change(path, owner, current, ACCOUNT) as db,
    ):
        interrupt_confirmation(db, sent)
    assert observed(path) == current
    with snapshot(path) as db:
        assert unresolved(db) == (sent.attempt_id,)
        assert db.execute("SELECT * FROM resource").fetchall() == []
        assert db.execute("SELECT * FROM pin_slot").fetchall() == []
        assert db.execute("SELECT * FROM readiness").fetchall() == []


def test_confirm_once_without_inventing_readiness(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        sent = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    result = identified(sent, "1", 2)
    saved = record_result(path, owner, observed(path), ACCOUNT, result)
    current = observed(path)
    assert record_result(path, owner, current, ACCOUNT, result) == saved
    assert observed(path) == current
    with snapshot(path) as db:
        attempt = read_attempt(db, sent.attempt_id)
        assert attempt.status is AttemptStatus.CONFIRMED
        assert attempt.result_id == "1"
        assert attempt.quote == INSTANCE
        assert saved.slot == 1
        row = db.execute(
            "SELECT ssh_at, pin_confirmed_at, mount_at, completed_at FROM readiness",
        ).fetchone()
        assert row == (None, None, None, None)
    different = replace(result, provenance=Provenance.RECOVERED)
    with pytest.raises(StateError, match="different"):
        record_result(path, owner, current, ACCOUNT, different)
    with pytest.raises(StateError, match="different"):
        record_result(path, owner, current, ACCOUNT, identified(sent, "2", 3))


def test_fresh_volume_and_instance_can_share_a_native_id(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        volume = start_rental(new_id(db), ACCOUNT, FRESH, prepared(VOLUME), 1)
    created = identified(volume, "9", 2)
    disk = record_result(path, owner, observed(path), ACCOUNT, created)
    request = prepared(INSTANCE)
    with change(path, owner, observed(path), ACCOUNT) as db:
        instance = record_dispatch(OperationIds(db, volume.op_id), ACCOUNT, request, 3)
    result = identified(instance, "9", 4)
    machine = record_result(path, owner, observed(path), ACCOUNT, result)
    assert machine.slot == 1
    assert disk.slot is None
    with snapshot(path) as db:
        key = disk.target.identity
        assert recorded(db, key, VOLUME.kind) == disk
        assert recorded(db, key, INSTANCE.kind) == machine
        assert read_attempt(db, volume.attempt_id).quote == VOLUME
        row = db.execute(
            "SELECT attached_volume_id, fresh_attempt_id FROM instance_terms",
        ).fetchone()
        assert row == ("9", volume.attempt_id)
