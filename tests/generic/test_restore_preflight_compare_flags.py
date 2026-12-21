#!/usr/bin/env python3
# Check that blockers, gaps, account changes and lost progress stay separate.
"""No acknowledgement flag unblocks a known blocker; incoming must be complete."""

from dataclasses import replace

from restore_compare_exposure import delete, exposure, gap, unreadable
from restore_compare_support import NEW, OLD, PROVIDER, create

from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.state.recovery import Recovery
from compute_ops.core.state.transactions import Stamp


def test_clean_comparison_needs_nothing() -> None:
    result = compare(exposure(), exposure())
    assert not result.blocked
    assert not result.needs_inspection_ack
    assert not result.needs_account_consent
    assert not result.needs_progress_ack


def test_outgoing_gap_is_its_own_flag_beside_known_blockers() -> None:
    old = create(1)
    result = compare(exposure(creates=(old,), gaps=(gap(),)), exposure())
    assert result.blocked
    assert result.needs_inspection_ack
    assert result.outgoing_gaps == (gap(),)
    assert len(result.lost_creates) == 1


def test_a_gap_alone_blocks_nothing() -> None:
    result = compare(exposure(gaps=(gap(),)), exposure())
    assert result.needs_inspection_ack
    assert not result.blocked


def test_partial_incoming_blocks_even_without_outgoing_evidence() -> None:
    result = compare(exposure(), exposure(gaps=(gap(),)))
    assert result.blocked
    assert result.incoming_gaps == (gap(),)


def test_known_account_change_is_not_a_blocker_by_itself() -> None:
    result = compare(exposure(), exposure(accounts=((PROVIDER, NEW),)))
    assert result.needs_account_consent
    assert not result.blocked
    (change,) = result.transitions
    assert (change.provider, change.outgoing, change.incoming) == (PROVIDER, OLD, NEW)


def test_same_account_is_no_transition() -> None:
    assert compare(exposure(), exposure()).transitions == ()


def test_all_flags_together_still_leave_the_blocker() -> None:
    outgoing = exposure(creates=(create(1),), deletes=(delete(1),), gaps=(gap(),))
    result = compare(outgoing, exposure(accounts=((PROVIDER, NEW),)))
    assert result.blocked
    assert result.needs_inspection_ack
    assert result.needs_account_consent
    assert len(result.lost_creates) == 1


def test_unreadable_outgoing_attempt_is_always_a_blocker() -> None:
    unknown = unreadable(1)
    for incoming in (
        exposure(),
        exposure(creates=(create(1),)),
        exposure(unreadable_creates=(unknown,)),
    ):
        result = compare(exposure(unreadable_creates=(unknown,)), incoming)
        assert result.lost_unreadable == (unknown,)
        assert result.blocked


def test_unreadable_incoming_attempt_blocks_a_clean_outgoing_state() -> None:
    unknown = unreadable(1)
    result = compare(exposure(), exposure(unreadable_creates=(unknown,)))
    assert result.incoming_unreadable == (unknown,)
    assert result.blocked


def test_lost_progress_is_separate_and_blocks_nothing() -> None:
    pending = Recovery(Stamp("installation", 7), "snapshot", 100, None, None)
    outgoing = replace(exposure(), recovery=pending)
    result = compare(outgoing, exposure())
    assert result.pending == pending
    assert result.needs_progress_ack
    assert not result.blocked
    assert not result.needs_inspection_ack


def test_progress_acknowledgement_cannot_waive_a_known_blocker() -> None:
    pending = Recovery(Stamp("installation", 7), "snapshot", 100, None, None)
    outgoing = replace(exposure(creates=(create(1),)), recovery=pending)
    result = compare(outgoing, exposure())
    assert result.needs_progress_ack
    assert result.blocked
