#!/usr/bin/env python3
# Check bounded create traces against an independent oracle, with make pytest.
"""No trace sends a duplicate, admits work while unknown, or replays a create."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, POLICY
from create_attempt_support import OK, Lookup, Sender, waiting
from creation_support import started
from fake_access import reopened
from rental_creation_model_support import durable, last_attempt, rent
from rental_model_support import blocked, name, predict, traces

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.rental_run import RentalRun
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.operations import resume
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from rental_model_support import Pair, Trace
    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt


def denied(bound: Bound, *, fresh: bool) -> None:
    """Require a new admission to be refused while anything is unsettled."""
    with pytest.raises(StateError), started(bound, FRESH if fresh else POLICY):
        pytest.fail("admitted while an attempt held a resource or was unknown")


def _finish(run: RentalRun) -> None:
    """Release the operation lock if the replay took it."""
    if run.owner.activity.current == run.attempt.op_id:
        run.finish()


def reconstructed(bound: Bound, last: Attempt, sender: Sender) -> None:
    """Resume the last attempt's operation under a new writer and try to send."""
    access = reopened(bound)
    with writer(bound.root) as owner:
        stamp = local_evidence(owner.root).observed
        resume(owner, Decision(stamp, bound.account, access.clock()), last.op_id)
        run = RentalRun(owner, bound.account, access.clock, last)
        try:
            create_attempt(run, sender, Lookup([]), waiting()[0])
        finally:
            _finish(run)


def replay(bound: Bound) -> None:
    """Rebuild the last attempt's run; every path to a send must be denied."""
    sender = Sender([OK])
    with pytest.raises(StateError):
        reconstructed(bound, last_attempt(bound), sender)
    assert sender.attempts == []


TRACES = traces()


@pytest.mark.parametrize("trace", TRACES, ids=[name(t) for t in TRACES])
def test_a_trace_matches_the_oracle_and_never_replays(
    installed_bound: Bound, trace: Trace
) -> None:
    fresh, sent, made = trace[0], 0, 0
    expected: list[Pair] = []
    labels: list[str] = []
    for script in trace[1:]:
        if blocked(expected):
            denied(installed_bound, fresh=fresh)
            continue
        pairs, count, new = predict(fresh=fresh, script=script)
        sender = rent(installed_bound, fresh=fresh, script=script)
        assert len(sender.attempts) == count
        labels += [a.label for a in sender.attempts]
        expected, sent, made = expected + pairs, sent + count, made + new
    assert durable(installed_bound) == (expected, len(expected), made)
    assert len(labels) == len(set(labels)) == sent
    replay(installed_bound)
    if blocked(expected):
        denied(installed_bound, fresh=fresh)
