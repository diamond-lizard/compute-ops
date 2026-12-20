#!/usr/bin/env python3
# Exercise durable evidence versus final bookkeeping with make pytest.
"""Startup completion must survive later changes in current connection trust."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import EMPTY_PINS, POLICY
from startup_support import INSTANCE_ID, startup
from state_support import ACCOUNT, observed, staged

from compute_ops.core.state.completion import complete_rental
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.pin_evidence import PinFile, PinRequest, PinTarget
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.core.state.pins import usable_pin
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.resources import Observation, Target
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_success_requires_previously_committed_evidence(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    with snapshot(run.path) as db:
        partial = readiness(db, run.attempt_id)
        assert partial.ssh_at == 6
        assert partial.endpoint == run.target.endpoint
        assert not partial.ready
    with run.write() as db:
        settle_pin(db, ACCOUNT, run.pending, PinFile(run.target, "first"), 7)
        with pytest.raises(StateError, match="uncommitted"):
            complete_rental(db, ACCOUNT, run.attempt_id, 8)
    with snapshot(run.path) as db:
        saved = readiness(db, run.attempt_id)
        assert saved.ready
        assert saved.completed_at is None
        assert saved.volume is None
    with run.write() as db:
        complete_rental(db, ACCOUNT, run.attempt_id, 9)
    after = observed(run.path)
    with run.write() as db:
        complete_rental(db, ACCOUNT, run.attempt_id, 10)
    assert observed(run.path) == after
    with snapshot(run.path) as db:
        missing = PinFile(run.target, None)
        assert not usable_pin(db, ACCOUNT, run.target, missing)
        completed = readiness(db, run.attempt_id)
        assert completed.ready
        assert completed.completed_at == 9
        disposition = db.execute("SELECT disposition FROM operation").fetchone()
        policy = db.execute("SELECT cleanup_policy FROM rental").fetchone()
        assert disposition == ("successful",)
        assert policy == ("settled",)


def test_manual_instance_needs_an_independent_committed_write(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    label = POLICY.prefix + "_" + "a" * 32
    instance = Target(INSTANCE_ID, ResourceKind.INSTANCE, label)
    with change(path, owner, first, ACCOUNT) as db:
        evidence = Observation(instance, 1, EMPTY_PINS)
        saved = adopt_manual(db, ACCOUNT, evidence, POLICY.prefix)
    assert saved.slot is not None
    target = PinTarget(INSTANCE_ID, saved.slot, "example.invalid:22")
    absent = PinFile(target, None)
    auto = PinRequest(target, attempt_id="a" * 32)
    with (
        pytest.raises(StateError, match="original instance attempt"),
        change(path, owner, observed(path), ACCOUNT) as db,
    ):
        begin_pin(db, ACCOUNT, auto, absent, 2)
    request = PinRequest(target, expected_fingerprint="verified")
    file = PinFile(target, "verified")
    with change(path, owner, observed(path), ACCOUNT) as db:
        pending = begin_pin(db, ACCOUNT, request, absent, 3)
        with pytest.raises(StateError, match="uncommitted"):
            settle_pin(db, ACCOUNT, pending, file, 3)
    with change(path, owner, observed(path), ACCOUNT) as db:
        settle_pin(db, ACCOUNT, pending, file, 4)
    with snapshot(path) as db:
        assert usable_pin(db, ACCOUNT, target, file)
        assert db.execute("SELECT * FROM readiness").fetchall() == []
