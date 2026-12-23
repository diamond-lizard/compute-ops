#!/usr/bin/env python3
# Check retry-or-quit against late matches and state changes with make pytest.
"""Nothing is released or authorized unless the final locked recheck is clean."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

import pytest
from operation_support import update
from retry_quit_support import Scene, earned, released, untouched
from settle_attempt_support import FakeLookup, Operator
from state_fixtures import viewed

from compute_ops.core.settlement_refusals import LiveMatchError, UnverifiedAbsenceError
from compute_ops.core.state.attempt_settlement import release
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.release_evidence import ReleaseReason
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.settlement_lookup import Observed

READS = [
    ([ExactMatch(ResourceId("vast", "77"))], LiveMatchError),
    ([Inconclusive.FAILED_READ], UnverifiedAbsenceError),
    ([Inconclusive.LABELS_UNAVAILABLE], UnverifiedAbsenceError),
    ([Inconclusive.AMBIGUOUS_MATCH], UnverifiedAbsenceError),
    ([Inconclusive.INCOMPLETE_INVENTORY], UnverifiedAbsenceError),
]


def pending(bound: Bound, answers: list[Observed] | None = None) -> Scene:
    """Offer a quit to the operator, who answers quit unless a test changes that."""
    lookup = FakeLookup(answers or [CompleteNegative()])
    return Scene(bound, earned(bound), lookup, Operator("quit"))


@pytest.mark.parametrize(("answers", "error"), READS)
def test_a_late_or_unclear_label_after_the_answer_never_releases(
    installed_bound: Bound, answers: list[Observed], error: type[Exception]
) -> None:
    scene = pending(installed_bound, answers)
    with pytest.raises(error):
        scene.decide()
    assert scene.operator.asked == 1
    assert untouched(installed_bound, scene.ticket)


def test_a_busy_writer_times_out_without_releasing(installed_bound: Bound) -> None:
    stack, scene = ExitStack(), pending(installed_bound)
    scene.operator.during = lambda: stack.enter_context(writer(installed_bound.root))
    with stack, pytest.raises(WriterBusyError, match="retry attempt settlement"):
        scene.decide()
    assert sum(scene.clock.slept) == 60.0
    assert untouched(installed_bound, scene.ticket)


def test_a_state_change_while_asking_refuses_the_answer(installed_bound: Bound) -> None:
    scene, sql = pending(installed_bound), "UPDATE attempt SET changed_at = changed_at"

    def touch() -> None:
        with writer(installed_bound.root) as owner, update(owner) as db:
            db.execute(sql)

    scene.operator.during = touch
    with pytest.raises(StateError, match="different cleanup state"):
        scene.decide()
    assert untouched(installed_bound, scene.ticket)


def test_a_concurrent_manual_release_is_not_taken_over(installed_bound: Bound) -> None:
    scene, root = pending(installed_bound), installed_bound.root

    def settle() -> None:
        with viewed(root) as db:
            attempt = read_attempt(db, scene.ticket.attempt_id)
        with writer(root) as owner:
            release(owner, installed_bound.account, attempt, 5000)

    scene.operator.during = settle
    with pytest.raises(StateError, match="nothing awaits settlement"):
        scene.decide()
    saved = released(installed_bound, scene.ticket)
    assert saved is not None
    assert saved.reason is ReleaseReason.SETTLEMENT
