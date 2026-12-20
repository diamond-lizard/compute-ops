#!/usr/bin/env python3
# Check linked ownership during explicit removal and later absence with make pytest.
"""Do not expose a gap or spend a second try on an exhausted instance."""

import fcntl
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from deletion_support import DISK, LIVE
from handoff_support import check_outcome, exhausted, explicit
from operation_support import busy, decision, object_path, update
from state_support import ACCOUNT

from compute_ops.core.state.cleanup_intent import authorize_cleanup
from compute_ops.core.state.delete_results import record_reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Absence, Recheck
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.operation_ids import Coverage
from compute_ops.core.state.operations import resume
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("continuing", [False, True])
@pytest.mark.parametrize("later", [False, True])
def test_linked_transfer_preserves_both_budgets(
    tmp_path: Path,
    *,
    continuing: bool,
    later: bool,
) -> None:
    old = exhausted(tmp_path)
    with writer(tmp_path) as owner:
        new, reply = explicit(owner)
        gone = replace(LIVE, presence=Presence.ABSENT)
        result = Recheck(new.delete_id, gone) if later else reply
        settle(owner, decision(owner, 12), result, continue_cleanup=continuing)
        check_outcome(tmp_path, old, new.delete_id, committed=True)
        assert not busy(tmp_path, new.op_id)
        assert busy(tmp_path, old.op_id) is continuing
        if not continuing:
            resume(owner, decision(owner, 13), old.op_id)
        with update(owner) as db:
            disk = authorize_cleanup(db, ACCOUNT, old.op_id, DISK, 14)
        assert disk.remaining == 1
        assert disk.spent == 0
        assert busy(tmp_path, disk.op_id)


@pytest.mark.parametrize("forget", [False, True])
def test_absence_without_a_current_destroy(tmp_path: Path, *, forget: bool) -> None:
    old = exhausted(tmp_path)
    gone = replace(LIVE, presence=Presence.ABSENT)
    with writer(tmp_path) as owner:
        settle(owner, decision(owner, 10), Absence(gone, forget_confirmed=forget))
        assert not busy(tmp_path, old.op_id)
        resume(owner, decision(owner, 11), old.op_id)
        with update(owner) as db:
            assert authorize_cleanup(db, ACCOUNT, old.op_id, DISK, 12).remaining == 1


def test_busy_secondary_prevents_publication(tmp_path: Path) -> None:
    old = exhausted(tmp_path)
    blocker = object_path(tmp_path, old.op_id)
    with writer(tmp_path) as owner, blocker.open("rb") as other:
        new, reply = explicit(owner)
        fcntl.flock(other, fcntl.LOCK_SH)
        with pytest.raises(StateError, match="busy"):
            settle(owner, decision(owner, 12), reply)
        assert busy(tmp_path, new.op_id)
        check_outcome(tmp_path, old, new.delete_id, committed=False)


def test_uncovered_reopening_rolls_back_the_reply(tmp_path: Path) -> None:
    old = exhausted(tmp_path)
    with writer(tmp_path) as owner:
        new, reply = explicit(owner)
        scope = frozenset({new.op_id})
        with pytest.raises(StateError, match="Missing operation"), update(owner) as db:
            record_reply(Coverage(db, scope), ACCOUNT, reply.debit, reply.report, 12)
        check_outcome(tmp_path, old, new.delete_id, committed=False)
