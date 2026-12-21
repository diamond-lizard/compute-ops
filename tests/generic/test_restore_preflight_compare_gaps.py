#!/usr/bin/env python3
# Check that distinct inspection gaps keep their section, reason and subject.
"""A disclosure is never merged or collapsed into one generic unknown."""

from restore_compare_exposure import exposure, gap
from restore_compare_support import attempt_id

from compute_ops.core.recovery.preflight_compare import compare
from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection


def test_outgoing_gaps_keep_each_section_reason_and_subject() -> None:
    gaps = (
        gap(None, GapSection.NAMESPACE, GapReason.LOST_ACTIVE),
        gap(attempt_id(1), GapSection.TERMS, GapReason.INVALID),
        gap(attempt_id(1), GapSection.TERMS, GapReason.MISSING),
    )
    result = compare(exposure(gaps=gaps), exposure())
    assert result.outgoing_gaps == gaps
    assert len(set(result.outgoing_gaps)) == 3


def test_incoming_gaps_are_reported_unchanged() -> None:
    gaps = (gap(attempt_id(2), GapSection.RECOVERY, GapReason.UNREADABLE),)
    result = compare(exposure(), exposure(gaps=gaps))
    assert result.incoming_gaps == gaps
    assert result.outgoing_gaps == ()
