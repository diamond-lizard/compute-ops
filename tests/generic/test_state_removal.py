#!/usr/bin/env python3
# Test local removal and stale-record reconciliation with make pytest.
"""A volume and instance sharing an ID must never share a deletion or pin."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import EMPTY_PINS, POLICY
from deletion_support import LIVE, Ledger
from startup_support import startup
from state_support import ACCOUNT, observed, owned

from compute_ops.core.state.completion import complete_rental
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.delete_resolution import observe_absence
from compute_ops.core.state.delete_results import reconcile_delete
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.core.state.pin_slots import PinInventory, slot_name
from compute_ops.core.state.pins import host_key, pending_pin, usable_pin
from compute_ops.core.state.removal import pending_disposal, retire_slot
from compute_ops.core.state.resources import Observation, Target, recorded
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_later_absence_preserves_record_until_confirmed_forget(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    file = run.pin()
    with run.write() as db:
        complete_rental(db, ACCOUNT, run.attempt_id, 9)
    ledger = Ledger(run.path, run.owner)
    intent = ledger.authorize(LIVE)
    ledger.charge(intent, LIVE)
    absent = replace(LIVE, presence=Presence.ABSENT)
    with run.write() as db:
        reconcile_delete(owned(db), ACCOUNT, intent.delete_id, absent, 30)
    gone = ledger.read(intent)
    assert gone.outcome is DeleteOutcome.GONE
    assert not gone.in_flight
    for check in (LIVE, replace(LIVE, presence=Presence.UNKNOWN)):
        with pytest.raises(StateError, match="absence"), run.write() as db:
            observe_absence(owned(db), ACCOUNT, check, 31, forget_confirmed=True)
    with snapshot(run.path) as db:
        assert recorded(db, LIVE.identity, LIVE.kind) is not None
        assert host_key(db, run.target.slot) is not None
    with run.write() as db:
        observe_absence(owned(db), ACCOUNT, absent, 32, forget_confirmed=True)
    assert ledger.read(intent).outcome is DeleteOutcome.FORGOTTEN
    with snapshot(run.path) as db:
        assert recorded(db, LIVE.identity, LIVE.kind) is None
        assert not usable_pin(db, ACCOUNT, run.target, file)
        assert host_key(db, run.target.slot) is None
        disposal = pending_disposal(db, LIVE.identity)
    assert disposal is not None
    occupied = PinInventory(frozenset({slot_name(disposal.slot)}))
    with pytest.raises(StateError, match="still exists"), run.write() as db:
        retire_slot(db, ACCOUNT, disposal, occupied)
    with run.write() as db:
        retire_slot(db, ACCOUNT, disposal, EMPTY_PINS)
    after = observed(run.path)
    with run.write() as db:
        retire_slot(db, ACCOUNT, disposal, EMPTY_PINS)
    assert observed(run.path) == after


def test_volume_deletion_preserves_equal_id_instance(tmp_path: Path) -> None:
    run = startup(tmp_path)
    ledger = Ledger(run.path, run.owner)
    disk = replace(LIVE, kind=ResourceKind.VOLUME)
    target = Target(disk.identity, disk.kind, POLICY.prefix + "_" + "a" * 32)
    with run.write() as db:
        adopt_manual(db, ACCOUNT, Observation(target, 8), POLICY.prefix)
    intent = ledger.authorize(disk)
    ledger.reply(ledger.charge(intent, disk), Reply.DELETED)
    with snapshot(run.path) as db:
        assert recorded(db, disk.identity, disk.kind) is None
        assert recorded(db, LIVE.identity, LIVE.kind) is not None
        assert pending_pin(db, run.target.slot) == run.pending
    instance = ledger.authorize(LIVE)
    ledger.reply(ledger.charge(instance, LIVE), Reply.DELETED)
    with snapshot(run.path) as db:
        assert pending_pin(db, run.target.slot) is None
        assert pending_disposal(db, LIVE.identity) is not None
