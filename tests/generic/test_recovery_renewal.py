#!/usr/bin/env python3
# Check recovery reauthorization and reconciliation with make pytest.
"""Only committed interactive renewals grant the current execution a debit."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from deletion_support import DISK, LIVE
from operation_support import decision
from recovery_execution_support import actions, approve, read, restored

from compute_ops.core.state.deletion_types import DeleteOutcome, Presence, TargetCheck
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Recheck
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operation_write import renew_consent
from compute_ops.core.state.operations import resume
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("target", [LIVE, DISK])
def test_release_revokes_even_a_committed_renewal_under_the_same_writer(
    tmp_path: Path,
    target: TargetCheck,
) -> None:
    restored(tmp_path)
    with writer(tmp_path) as first:
        intent, original = approve(first, target)
        preview = decision(first, 102)
    fresh = replace(target, interactive_at=preview.expected)
    with writer(tmp_path) as owner:
        with pytest.raises(StateError, match="execution lock"):
            renew_consent(owner, preview, intent, fresh)
        resume(owner, preview, intent.op_id)
        with pytest.raises(StateError, match="fresh interactive"):
            renew_consent(owner, preview, intent, original)
        assert actions(tmp_path) == ["authorize"]
        renew_consent(owner, preview, intent, fresh)
        current = decision(owner, 103)
        with pytest.raises(StateError, match="fresh interactive"):
            debit(owner, current, intent, original)
        owner.activity.release()
        resume(owner, current, intent.op_id)
        with pytest.raises(StateError, match="fresh interactive"):
            debit(owner, current, intent, fresh)
    assert actions(tmp_path) == ["authorize", "reauthorize"]
    assert read(tmp_path, intent) == intent


@pytest.mark.parametrize("target", [LIVE, DISK])
def test_reconcile_before_renewal_does_not_refund_an_interrupted_try(
    tmp_path: Path,
    target: TargetCheck,
) -> None:
    restored(tmp_path)
    with writer(tmp_path) as first:
        initial, live = approve(first, target)
        debit(first, decision(first, 102), initial, live)
    with writer(tmp_path) as second:
        check = decision(second, 103)
        resume(second, check, initial.op_id)
        settle(second, check, Recheck(initial.delete_id, target))
        remaining = read(tmp_path, initial)
        assert remaining.remaining == 1
        assert not remaining.in_flight
        preview = decision(second, 104)
        with pytest.raises(StateError, match="fresh interactive"):
            debit(second, preview, remaining, live)
    fresh = replace(target, interactive_at=preview.expected)
    with writer(tmp_path) as third:
        resume(third, preview, remaining.op_id)
        renew_consent(third, preview, remaining, fresh)
        assert debit(third, decision(third, 105), remaining, fresh).ordinal == 2
    assert read(tmp_path, remaining).remaining == 0


@pytest.mark.parametrize("target", [LIVE, DISK])
def test_unknown_holds_and_absence_closes_without_new_consent(
    tmp_path: Path,
    target: TargetCheck,
) -> None:
    restored(tmp_path)
    with writer(tmp_path) as first:
        intent, _ = approve(first, target)
    with writer(tmp_path) as second:
        check = decision(second, 102)
        resume(second, check, intent.op_id)
        unknown = replace(target, presence=Presence.UNKNOWN)
        settle(second, check, Recheck(intent.delete_id, unknown))
        assert read(tmp_path, intent) == intent
        gone = replace(target, presence=Presence.ABSENT)
        settle(second, decision(second, 103), Recheck(intent.delete_id, gone))
    assert read(tmp_path, intent).outcome is DeleteOutcome.GONE
    assert actions(tmp_path) == ["authorize", "outcome"]
