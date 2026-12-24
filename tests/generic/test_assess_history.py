#!/usr/bin/env python3
# Block on unfinished, unresolved or unretired work in the installed history.
"""Retirement ends an operation without settling what it left unknown."""

from dataclasses import replace
from decimal import Decimal

import pytest
from assessment_support import (
    LABEL,
    MACHINE,
    RUNNING,
    deletion,
    installed,
    operation,
    record,
)

from compute_ops.core.recovery.assess_classify import Verdict, classify
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.state.attempts import Attempt, AttemptStatus
from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.readiness import Readiness
from compute_ops.core.state.terms import Applicability, Bandwidth, InstanceTerms, Quote

FREE = Bandwidth(Applicability.NOT_APPLICABLE)
QUOTE = Quote("offer", "USD", InstanceTerms(10, Decimal("0.5"), FREE, FREE))
NOTHING = (None,) * 11
UNREADY = Readiness("a1", "op-1", MACHINE, *NOTHING)
REMOVED = replace(UNREADY, gone_at=5)
LIVE = replace(RUNNING, label=LABEL)


@pytest.mark.parametrize("status", [AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR])
def test_a_retired_creation_stays_unresolved(status: AttemptStatus) -> None:
    attempt = Attempt("a1", "op-1", "vast", LABEL, status, QUOTE, None, None)
    (found,) = classify(installed(operation(attempt))).blockers
    assert (found.code, found.attempt_id) == (Code.UNRESOLVED_CREATION, "a1")
    assert (found.ref, found.terms) == (None, QUOTE)


@pytest.mark.parametrize(
    ("live", "code"),
    [
        (Liveness.ACTIVE, Code.ACTIVE_OPERATION),
        (Liveness.UNKNOWN, Code.UNKNOWN_OPERATION),
        (Liveness.INACTIVE, Code.UNFINISHED_OPERATION),
    ],
)
def test_unfinished_operations_block(live: Liveness, code: Code) -> None:
    (found,) = classify(installed(operation(live=live))).blockers
    assert (found.code, found.operation_id) == (code, "op-1")


def test_retired_incomplete_readiness_blocks_a_live_instance() -> None:
    snapshot = installed(operation(UNREADY), records=(record(),), live=(LIVE,))
    (found,) = classify(snapshot).blockers
    assert (found.code, found.ref) == (Code.INCOMPLETE_READINESS, MACHINE)


def test_listing_absence_alone_does_not_waive_readiness() -> None:
    result = classify(installed(operation(UNREADY), records=(record(),)))
    assert [f.code for f in result.blockers] == [Code.INCOMPLETE_READINESS]
    assert [f.code for f in result.acknowledgements] == [Code.DISAPPEARED]


def test_a_recorded_removal_of_the_attempt_waives_readiness() -> None:
    assert classify(installed(operation(REMOVED))).verdict is Verdict.CLEAN


def test_a_removal_of_the_same_native_id_does_not_waive_readiness() -> None:
    stale = operation(UNREADY, deletion(outcome=DeleteOutcome.FORGOTTEN))
    result = classify(installed(stale, records=(record(),)))
    assert [f.code for f in result.blockers] == [Code.INCOMPLETE_READINESS]


def test_a_forgotten_instance_never_proven_gone_does_not_block() -> None:
    forgotten = operation(UNREADY, deletion(outcome=DeleteOutcome.FORGOTTEN))
    assert not classify(installed(forgotten)).blockers


def test_a_gone_attempt_that_is_still_recorded_only_disappeared() -> None:
    gone = operation(REMOVED, deletion(outcome=DeleteOutcome.GONE))
    result = classify(installed(gone, records=(record(),)))
    assert result.verdict is Verdict.ACKNOWLEDGE
    assert [f.code for f in result.acknowledgements] == [Code.DISAPPEARED]


def test_historical_authority_that_was_not_retired_blocks() -> None:
    stale = deletion(outcome=DeleteOutcome.EXHAUSTED, retired_at=None)
    snapshot = installed(operation(stale), records=(record(),), live=(LIVE,))
    result = classify(snapshot)
    assert [f.code for f in result.blockers] == [Code.UNRETIRED_AUTHORITY]
    assert result.verdict is Verdict.BLOCKED
