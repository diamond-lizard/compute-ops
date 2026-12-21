#!/usr/bin/env python3
# Check the recheck boundary keeps its durable order, with make pytest.
"""The rejection precedes the callback and the fresh attempt precedes its send."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, prepared
from create_attempt_support import LIMITED, OK, Lookup, Sender, count, waiting
from creation_support import started, status_of
from state_fixtures import viewed

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.create_attempt_types import Unidentified
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.creation_request import CreateRequest
    from compute_ops.providers.base.identity import ResourceId


class Killed(BaseException):
    """A hard interruption that no create code may swallow."""


@dataclass(slots=True)
class Probing:
    """Send like the scripted sender, noting what the root held at each send."""

    inner: Sender
    bound: Bound
    held: list[tuple[AttemptStatus, int]] = field(default_factory=list)

    def __call__(self, attempt: Attempt, /) -> ResourceId | Unidentified:
        """Read the attempt and the attempt count durably, then send."""
        status = status_of(self.bound, attempt.attempt_id)
        self.held.append((status, count(self.bound, "attempt")))
        return self.inner(attempt)


def stage_of(bound: Bound) -> str:
    """Read the operation's durable current stage."""
    with viewed(bound.root) as db:
        stage = db.execute("SELECT stage FROM operation").fetchone()[0]
    assert isinstance(stage, str)
    return stage


def test_the_rejection_and_fresh_attempt_are_durable_around_the_recheck(
    installed_bound: Bound,
) -> None:
    seen: list[tuple[AttemptStatus, str, int]] = []
    probe = Probing(Sender([LIMITED, OK]), installed_bound)
    with started(installed_bound) as run:
        first = run.attempt.attempt_id

        def recheck() -> CreateRequest:
            held = status_of(installed_bound, first)
            rows = count(installed_bound, "attempt")
            seen.append((held, stage_of(installed_bound), rows))
            return prepared(INSTANCE)

        outcome = create_attempt(run, probe, Lookup([]), waiting()[0], recheck)
    assert isinstance(outcome, Created)
    assert seen == [(AttemptStatus.ABANDONED, "retry_wait", 1)]
    unconfirmed = AttemptStatus.UNCONFIRMED
    assert probe.held == [(unconfirmed, 1), (unconfirmed, 2)]


def test_an_interrupted_recheck_leaves_the_window_and_never_replays(
    installed_bound: Bound,
) -> None:
    def recheck() -> CreateRequest:
        raise Killed

    sender = Sender([LIMITED, OK])
    with started(installed_bound) as run:
        first = run.attempt.attempt_id
        with pytest.raises(Killed):
            create_attempt(run, sender, Lookup([]), waiting()[0], recheck)
        with pytest.raises(StateError):
            create_attempt(
                run, sender, Lookup([]), waiting()[0], lambda: prepared(INSTANCE)
            )
    assert len(sender.attempts) == 1
    assert status_of(installed_bound, first) is AttemptStatus.ABANDONED
    assert count(installed_bound, "attempt") == 1
    with viewed(installed_bound.root) as db:
        window = db.execute("SELECT retry_attempt_id FROM rental").fetchone()[0]
    stage = stage_of(installed_bound)
    assert (window, stage) == (first, "retry_wait")
