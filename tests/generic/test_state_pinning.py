#!/usr/bin/env python3
# Test independent recording and trust conflicts with make pytest.
"""Current trust must never manufacture or replace original readiness facts."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from startup_support import startup
from state_support import ACCOUNT, observed

from compute_ops.core.state.bootstrap import record_ssh
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.pin_evidence import PinFile, PinRequest, PinSource
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.core.state.pins import host_key, pending_pin, usable_pin
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_independent_write_cannot_fill_a_bootstrap_gap(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    absent = PinFile(run.target, None)
    request = PinRequest(run.target, expected_fingerprint="verified")
    with pytest.raises(StateError, match="pending"), run.write() as db:
        begin_pin(db, ACCOUNT, request, absent, 7)
    with run.write() as db:
        settle_pin(db, ACCOUNT, run.pending, absent, 8)
    with pytest.raises(StateError, match="already started"), run.write() as db:
        begin_pin(db, ACCOUNT, run.pending.request, absent, 9)
    with run.write() as db:
        intent = begin_pin(db, ACCOUNT, request, absent, 10)
    with pytest.raises(StateError, match="Independent"), run.write() as db:
        record_ssh(db, ACCOUNT, intent, 11)
    with pytest.raises(StateError, match="fingerprint"), run.write() as db:
        settle_pin(db, ACCOUNT, intent, PinFile(run.target, "wrong"), 12)
    file = PinFile(run.target, "verified")
    with snapshot(run.path) as db:
        restored = pending_pin(db, run.target.slot)
        assert restored is not None
        assert not usable_pin(db, ACCOUNT, run.target, file)
    with run.write() as db:
        settle_pin(db, ACCOUNT, restored, file, 13)
    with snapshot(run.path) as db:
        facts = readiness(db, run.attempt_id)
        assert facts.ssh_at == 6
        assert facts.pin_at is None
        assert not facts.ready
        assert usable_pin(db, ACCOUNT, run.target, file)
        assert not usable_pin(db, ACCOUNT, run.target, absent)


def test_changed_endpoint_keeps_original_fingerprint(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    original = run.pin()
    new = replace(run.target, endpoint="new.invalid:22")
    request = PinRequest(new, expected_fingerprint="verified")
    changed = PinFile(new, "verified")
    with snapshot(run.path) as db:
        assert not usable_pin(db, ACCOUNT, new, original)
        before = readiness(db, run.attempt_id)
    conflict = replace(original, fingerprint="unknown")
    with pytest.raises(StateError, match="Conflicting"), run.write() as db:
        begin_pin(db, ACCOUNT, request, conflict, 8)
    with run.write() as db:
        intent = begin_pin(db, ACCOUNT, request, original, 9)
    with snapshot(run.path) as db:
        assert not usable_pin(db, ACCOUNT, run.target, original)
    with run.write() as db:
        settle_pin(db, ACCOUNT, intent, changed, 10)
    after = observed(run.path)
    with run.write() as db:
        settle_pin(db, ACCOUNT, intent, changed, 11)
    assert observed(run.path) == after
    with snapshot(run.path) as db:
        assert usable_pin(db, ACCOUNT, new, changed)
        assert not usable_pin(db, ACCOUNT, run.target, original)
        assert readiness(db, run.attempt_id) == before
        assert before.fingerprint == original.fingerprint
        saved = host_key(db, new.slot)
        assert saved is not None
        assert saved.source is PinSource.INDEPENDENT
        assert saved.recorded_at == 10
