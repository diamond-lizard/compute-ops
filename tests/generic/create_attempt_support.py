#!/usr/bin/env python3
# Supply scripted sends and lookups for the live create attempt service tests.
"""Behavioural fakes that record every call and never touch a provider."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from candidate_support import Candidates
from fake_waiting import FakeClock, instant_waiting
from state_fixtures import viewed

from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from state_fixtures import Bound

    from compute_ops.core.create_attempt_types import Unidentified
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult

type Reply = ResourceId | Unidentified | BaseException
type Seen = LookupResult[Target] | Callable[[ResourceKind, str], LookupResult[Target]]


def failed(cause: FailureCause, *, proven: bool = False) -> ProviderCallError:
    """Build the classified failure an adapter raises from a create."""
    unknown = RejectionCertainty.UNKNOWN
    certainty = RejectionCertainty.PROVEN_REJECTED if proven else unknown
    return ProviderCallError(ProviderFailure(cause, certainty), "scripted failure")


LOST = failed(FailureCause.NETWORK)
LIMITED = failed(FailureCause.RATE_LIMIT, proven=True)
OK = ResourceId("vast", "31")


def count(bound: Bound, table: str) -> int:
    """Count the rows of one table in a fresh durable snapshot."""
    with viewed(bound.root) as db:
        return int(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0])  # noqa: S608


@dataclass(slots=True)
class Sender:
    """Answer each send with the next scripted reply and keep every attempt."""

    replies: Sequence[Reply]
    attempts: list[Attempt] = field(default_factory=list)

    def __call__(self, attempt: Attempt, /) -> ResourceId | Unidentified:
        """Record the attempt, then return or raise the scripted reply."""
        reply = self.replies[len(self.attempts)]
        self.attempts.append(attempt)
        if isinstance(reply, BaseException):
            raise reply
        return reply


@dataclass(slots=True)
class Lookup(Candidates):
    """Answer each read with the next observation, repeating the last."""

    script: Sequence[Seen]
    calls: list[tuple[ResourceKind, str]] = field(default_factory=list)

    def observe(
        self, kind: ResourceKind, label: str, _machine_id: int | None = None
    ) -> LookupResult[Target]:
        """Record the question and answer it from the script."""
        self.calls.append((kind, label))
        seen = self.script[min(len(self.calls), len(self.script)) - 1]
        return seen(kind, label) if callable(seen) else seen


def exact(native_id: str, label: str | None = None) -> Seen:
    """Observe a resource under the asked label, or under a different one."""

    def seen(kind: ResourceKind, asked: str) -> LookupResult[Target]:
        return ExactMatch(Target(ResourceId("vast", native_id), kind, label or asked))

    return seen


def waiting(timeout: float = 60.0) -> tuple[Waiting, FakeClock]:
    """Return a bounded wait on a clock that advances only by sleeping."""
    clock = FakeClock()
    return instant_waiting(clock, timeout), clock
