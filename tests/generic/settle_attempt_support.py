#!/usr/bin/env python3
# Build real disposable attempts and scripted answers for settlement tests.
"""Local state is real; the provider, the operator and the clock are scripted."""

import io
from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING

from attempt_support import FRESH, POLICY
from candidate_support import Candidates
from fake_terminal import FakeTerminal
from fake_waiting import FakeClock, instant_waiting
from operation_support import start, update
from state_fixtures import ScriptedOwner, bind, viewed
from state_support import ACCOUNT

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.settle_attempt import Request, Session, settle_attempt
from compute_ops.core.state.attempts import mark_unclear, read_attempt
from compute_ops.core.state.locks import writer
from compute_ops.core.state_access import StateAccess

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from state_fixtures import Bound

    from compute_ops.core.settlement_lookup import Lookup, Observed
    from compute_ops.core.state.attempts import Attempt, AttemptStatus
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(slots=True)
class FakeLookup(Candidates):
    """Scripted observations, the last one repeating; records each call."""

    answers: list[Observed]
    provider: str = "vast"
    calls: list[tuple[ResourceKind, str]] = field(default_factory=list)

    def observe(self, kind: ResourceKind, label: str) -> Observed:
        """Record the lookup and give the next scripted observation."""
        self.calls.append((kind, label))
        return self.answers[min(len(self.calls), len(self.answers)) - 1]


@dataclass(slots=True)
class Operator:
    """Answers each question after running an optional action."""

    reply: str = "yes"
    during: Callable[[], object] | None = None
    asked: int = 0

    def __call__(self, _: str) -> str:
        """Count the question, act while the operator thinks, then answer."""
        self.asked += 1
        if self.during is not None:
            self.during()
        return self.reply

    def confirmation(self) -> Confirmation:
        """Return a confirmation asking this operator at a pretend terminal."""
        return Confirmation(ask=self, output=io.StringIO(), input_stream=FakeTerminal())


def pending(parent: Path, *, volume: bool = False) -> tuple[Bound, Attempt]:
    """Publish a root holding one unclear instance or volume attempt."""
    bound = bind(parent)
    with writer(bound.root) as owner:
        attempt = start(owner, FRESH if volume else POLICY)
    with writer(bound.root) as owner, update(owner) as db:
        mark_unclear(db, ACCOUNT, attempt.attempt_id, 2)
    return bound, attempt


def access_to(
    bound: Bound, *proofs: VerifiedAccount | None
) -> tuple[StateAccess, ScriptedOwner]:
    """Return access whose verifier answers each call with the next proof."""
    owner = ScriptedOwner(proofs or (bound.account,))
    return StateAccess(bound.root, owner, count(1000).__next__), owner


def run(
    access: StateAccess, lookup: Lookup, attempt_id: str, ask: Confirmation
) -> None:
    """Settle one attempt with this paired session, never really waiting."""
    request = Request(attempt_id, ask, instant_waiting(FakeClock()))
    settle_attempt(access.root, lambda _: Session(access, lookup), request)


def status(root: Path, attempt_id: str) -> AttemptStatus:
    """Read the attempt's current status from a fresh snapshot."""
    with viewed(root) as db:
        return read_attempt(db, attempt_id).status
