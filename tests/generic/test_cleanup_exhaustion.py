#!/usr/bin/env python3
# Check exhaustion, later removal and release guards with make pytest.
"""A failed instance deletion must not consume or release the volume budget."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from cleanup_support import cleanup, interrupted, possible_instance, rechecked
from deletion_support import DISK, LIVE
from startup_support import startup
from state_support import ACCOUNT, owned

from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.delete_results import reconcile_delete
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.core.state.release_evidence import (
    ReleaseReason,
    Settlement,
    released_label,
)
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.settlement import release_attempt
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.core.state.volume_risk import require_reusable

if TYPE_CHECKING:
    from pathlib import Path


def test_spent_instance_budget_still_protects_the_disk(tmp_path: Path) -> None:
    ledger, op_id = interrupted(startup(tmp_path, replace(FRESH, cleanup_limit=1)))
    instance = cleanup(ledger, op_id, LIVE)
    ledger.charge(instance, LIVE)
    with ledger.write() as db:
        reconcile_delete(owned(db), ACCOUNT, instance.delete_id, LIVE, 21)
    with ledger.write() as db:
        recover_rental(db, ACCOUNT, op_id, 22)
    for target in (LIVE, DISK):
        with pytest.raises(StateError, match="eligible"):
            cleanup(ledger, op_id, target)
    with snapshot(ledger.path) as db, pytest.raises(StateError, match="reserved"):
        require_reusable(db, DISK.identity)
    explicit = ledger.authorize(LIVE, 1)
    ledger.reply(ledger.charge(explicit, LIVE), Reply.DELETED)
    volume = cleanup(ledger, op_id, DISK)
    assert volume.remaining == 1
    ledger.reply(ledger.charge(volume, DISK), Reply.REFUSED)
    with snapshot(ledger.path) as db:
        require_reusable(db, DISK.identity)
        assert cleanup_state(db, op_id).volume_policy == "settled"
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, op_id, DISK)


def test_absence_after_an_unanswered_try_needs_another_delete_first(
    tmp_path: Path,
) -> None:
    ledger, op_id = interrupted(startup(tmp_path, FRESH))
    intent = cleanup(ledger, op_id, LIVE)
    ledger.charge(intent, LIVE)
    gone = replace(LIVE, presence=Presence.ABSENT)
    with ledger.write() as db:
        reconcile_delete(owned(db), ACCOUNT, intent.delete_id, gone, 22)
    held = ledger.read(intent)
    assert (held.spent, held.in_flight) == (1, False)
    assert held.outcome is DeleteOutcome.PENDING
    with pytest.raises(StateError, match="order"):
        cleanup(ledger, op_id, DISK)
    ledger.reply(ledger.charge(held, gone), Reply.DELETED)
    assert cleanup(ledger, op_id, DISK).remaining == FRESH.cleanup_limit


def test_release_after_disk_success_never_reopens_cleanup(tmp_path: Path) -> None:
    ledger, sent = possible_instance(tmp_path)
    answer = Settlement(
        sent.attempt_id,
        LIVE.kind,
        sent.label,
        negative=True,
        decision=ReleaseReason.QUIT,
    )
    with pytest.raises(StateError, match="pending cleanup"), ledger.write() as db:
        release_attempt(db, ACCOUNT, answer, 9)
    disk = cleanup(ledger, sent.op_id, rechecked(ledger, sent))
    ledger.reply(ledger.charge(disk, rechecked(ledger, sent)), Reply.DELETED)
    with ledger.write() as db:
        release_attempt(db, ACCOUNT, answer, 31)
    with snapshot(ledger.path) as db:
        assert released_label(db, ACCOUNT.provider, LIVE.kind, sent.label) is not None
        assert not unresolved(db)
        assert cleanup_state(db, sent.op_id).policy == "settled"
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, sent.op_id, LIVE)
