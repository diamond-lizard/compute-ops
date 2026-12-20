#!/usr/bin/env python3
# Check failed startup cleanup ordering with make pytest.
"""Prove target isolation, pre-intent protection and surviving volume linkage."""

import sqlite3
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, MOUNT, POLICY
from cleanup_support import cleanup, interrupted, possible_instance
from deletion_support import DISK, LIVE
from startup_support import startup
from state_support import ACCOUNT, owned

from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.delete_resolution import observe_absence
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.deletions import pending_for
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.volume_risk import require_reusable

if TYPE_CHECKING:
    from pathlib import Path


def test_instance_before_fresh_volume_with_independent_budgets(tmp_path: Path) -> None:
    policy = replace(FRESH, cleanup_limit=2, cleanup_wait_s=17)
    ledger, op_id = interrupted(startup(tmp_path, policy))
    with snapshot(ledger.path) as db:
        assert pending_for(db, DISK) is None
        with pytest.raises(StateError, match="reserved"):
            require_reusable(db, DISK.identity)
    for wrong in (DISK, replace(LIVE, presence=Presence.UNKNOWN)):
        with pytest.raises(StateError, match="eligible"):
            cleanup(ledger, op_id, wrong)
    with pytest.raises(StateError, match="instance"):
        ledger.authorize(DISK)
    first = cleanup(ledger, op_id, LIVE)
    assert first.budget.wait_s == 17
    ledger.reply(ledger.charge(first, LIVE), Reply.REFUSED)
    resumed = cleanup(ledger, op_id, LIVE)
    assert resumed.delete_id == first.delete_id
    assert resumed.remaining == 1
    ledger.reply(ledger.charge(resumed, LIVE), Reply.DELETED)
    with snapshot(ledger.path) as db:
        assert recorded(db, LIVE.identity, LIVE.kind) is None
        assert cleanup_state(db, op_id).first is DISK.kind
    volume = cleanup(ledger, op_id, DISK)
    assert volume.remaining == 2
    assert volume.budget == first.budget
    ledger.reply(ledger.charge(volume, DISK), Reply.DELETED)
    with snapshot(ledger.path) as db:
        assert recorded(db, DISK.identity, DISK.kind) is None
        assert cleanup_state(db, op_id).policy == "settled"


def test_preexisting_attachment_never_confers_volume_authority(tmp_path: Path) -> None:
    mount = replace(MOUNT, existing=DISK.identity)
    ledger, op_id = interrupted(startup(tmp_path, replace(POLICY, attachment=mount)))
    intent = cleanup(ledger, op_id, LIVE)
    ledger.reply(ledger.charge(intent, LIVE), Reply.DELETED)
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, op_id, DISK)
    with snapshot(ledger.path) as db:
        assert cleanup_state(db, op_id).volume is None


def test_external_removal_keeps_stale_record_but_unblocks_disk(tmp_path: Path) -> None:
    ledger, op_id = interrupted(startup(tmp_path, FRESH))
    with ledger.write() as db:
        observe_absence(owned(db), ACCOUNT, replace(LIVE, presence=Presence.ABSENT), 9)
    with snapshot(ledger.path) as db:
        assert recorded(db, LIVE.identity, LIVE.kind) is not None
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, op_id, LIVE)
    assert cleanup(ledger, op_id, DISK).identity == DISK.identity


def test_disappearance_requires_a_confirmed_resource(tmp_path: Path) -> None:
    ledger, sent = possible_instance(tmp_path)
    with ledger.write() as db, pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "UPDATE attempt SET gone_at = 10 WHERE attempt_id = ?",
            (sent.attempt_id,),
        )
    with snapshot(ledger.path) as db:
        instance = cleanup_state(db, sent.op_id).instance
        assert instance is not None
        assert not instance.gone
