#!/usr/bin/env python3
# Run a real rental on an injected clock that can fail while a create is saved.
"""The clock is the run's own dependency; state, writer and account are real."""

from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from attempt_support import INSTANCE, POLICY
from fake_access import Ticks
from state_fixtures import ScriptedOwner, viewed

from compute_ops.core.rental_start import begin_rental
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state_access import StateAccess

if TYPE_CHECKING:
    from collections.abc import Iterator

    from state_fixtures import Bound

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.attempts import Attempt


@dataclass
class Clock:
    """Raise each queued failure once, then keep counting."""

    failures: list[BaseException] = field(default_factory=list)
    ticks: Ticks = field(default_factory=Ticks)

    def __call__(self) -> int:
        """Fail if asked to, otherwise give the next reading."""
        if self.failures:
            raise self.failures.pop(0)
        return self.ticks()


@contextmanager
def held(bound: Bound, clock: Clock) -> Iterator[RentalRun]:
    """Begin an instance rental whose time comes from this clock."""
    access = StateAccess(bound.root, ScriptedOwner((bound.account,)), clock)
    args = (access, bound.account, POLICY, INSTANCE, lambda: None)
    with begin_rental(*args) as (run, _):
        yield run


def saved(bound: Bound, attempt_id: str) -> Attempt:
    """Read an attempt from a fresh durable snapshot."""
    with viewed(bound.root) as db:
        return read_attempt(db, attempt_id)
