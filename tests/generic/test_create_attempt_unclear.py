#!/usr/bin/env python3
# Check late answers, bad waits and unproven limits stay unresolved, with make pytest.
"""Nothing here may look like a clean negative, a match or permission to resend."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, prepared
from create_attempt_support import (
    LIMITED,
    LOST,
    OK,
    Lookup,
    Sender,
    count,
    exact,
    waiting,
)
from creation_support import started, status_of

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Refused, Unresolved
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    Inconclusive,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from collections.abc import Callable

    from create_attempt_support import Seen
    from fake_waiting import FakeClock
    from state_fixtures import Bound

    from compute_ops.core.state.resources import Target
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult


def _late(clock: FakeClock, answer: Seen) -> Seen:
    """Answer only once the whole wait has passed, as a slow provider would."""

    def seen(kind: ResourceKind, label: str) -> LookupResult[Target]:
        clock.now += 60
        return answer(kind, label) if callable(answer) else answer

    return seen


@pytest.mark.parametrize(
    "script",
    [
        lambda c: [_late(c, CompleteNegative())],
        lambda c: [CompleteNegative(), _late(c, CompleteNegative())],
        lambda c: [_late(c, exact("4242"))],
        lambda c: [CompleteNegative(), _late(c, exact("4242"))],
    ],
    ids=["only-negative", "last-negative", "only-exact", "last-exact"],
)
def test_an_answer_at_the_cutoff_is_late_never_a_negative_or_a_match(
    installed_bound: Bound, script: Callable[[FakeClock], list[Seen]]
) -> None:
    wait, clock = waiting()
    with started(installed_bound) as run:
        outcome = create_attempt(run, Sender([LOST]), Lookup(script(clock)), wait)
        status = status_of(installed_bound, run.attempt.attempt_id)
        sent = run.attempt.attempt_id
    assert outcome == Unresolved(Inconclusive.FAILED_READ, sent)
    assert (status, count(installed_bound, "resource")) == (AttemptStatus.UNCLEAR, 0)


def test_an_unusable_wait_is_refused_before_anything_is_sent(
    installed_bound: Bound,
) -> None:
    sender = Sender([LOST])
    with started(installed_bound) as run:
        with pytest.raises(ValueError, match="finite positive"):
            create_attempt(run, sender, Lookup([]), waiting(0.0)[0])
        assert sender.attempts == []


def test_exhausted_rate_limits_end_in_a_refusal(installed_bound: Bound) -> None:
    sender = Sender([LIMITED, LIMITED, OK])
    with started(installed_bound) as run:
        outcome = create_attempt(
            run, sender, Lookup([]), waiting()[0], lambda: prepared(INSTANCE)
        )
    assert outcome == Refused(LIMITED.failure)
    assert len(sender.attempts) == 2
