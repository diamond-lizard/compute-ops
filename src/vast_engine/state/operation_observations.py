#!/usr/bin/env python3
# Distinguish normal active gaps from independent evidence in both reports.
"""Only exact, currently executing targets can explain transient inventory gaps."""

from dataclasses import dataclass
from typing import Self

from vast_engine.identity import ResourceId, ResourceKind
from vast_engine.state.attempts import Attempt, AttemptStatus
from vast_engine.state.deletions import Deletion
from vast_engine.state.installation import Installation
from vast_engine.state.operation_probe import Liveness, LockProbe
from vast_engine.state.readiness import Readiness
from vast_engine.state.schema import StateError


@dataclass(frozen=True, slots=True)
class Outcome:
    """Durable identity and progress, including a proven historical outcome."""

    op_id: str
    provider: str
    origin: str
    purpose: str
    stage: str
    disposition: str
    ended_at: int | None

    @property
    def terminal(self) -> bool:
        """Reject contradictions rather than converting them into activity."""
        ended = self.disposition in ("successful", "failed", "retired")
        if ended != (self.ended_at is not None):
            message = "Inconsistent operation outcome; inspect local state"
            raise StateError(message)
        return ended


@dataclass(frozen=True, slots=True)
class Work:
    """Retain known targets and liabilities even after the owner has stopped."""

    outcome: Outcome
    attempts: tuple[Attempt, ...]
    deletions: tuple[Deletion, ...]
    startup: Readiness | None
    existing_volume: str | None
    uncertain_deletes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ObservedOperation:
    """One operation at the probe, checked against a second durable snapshot."""

    work: Work
    liveness: Liveness

    @classmethod
    def inspect(
        cls, tree: Installation, work: Work, origin: str, probe: LockProbe
    ) -> Self:
        """Probe only unfinished work from this installation."""
        outcome = work.outcome
        if outcome.terminal:
            return cls(work, Liveness.TERMINAL)
        if outcome.origin != origin:
            return cls(work, Liveness.UNKNOWN)
        return cls(work, probe(tree, outcome.op_id))

    def creating(self, identity: ResourceId, kind: ResourceKind, label: str) -> bool:
        """Match only a current creation awaiting recording, never a released ID."""
        if self.liveness is not Liveness.ACTIVE:
            return False
        if self.work.outcome.stage not in (f"{kind.value}_create", "lookup"):
            return False
        return any(
            attempt.provider == identity.provider
            and attempt.quote.kind is kind
            and attempt.label == label
            and attempt.status in (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR)
            and attempt.candidate_id in (None, identity.native_id)
            for attempt in self.work.attempts
        )

    def deleting(self, identity: ResourceId, kind: ResourceKind) -> bool:
        """Explain a missing target only during its own in-flight delete."""
        if self.liveness is not Liveness.ACTIVE:
            return False
        if self.work.outcome.stage not in ("deletion", f"cleanup_{kind.value}"):
            return False
        return any(
            intent.identity == identity
            and intent.kind is kind
            and intent.in_flight
            and intent.retired_at is None
            and intent.resolved_at is None
            and intent.delete_id not in self.work.uncertain_deletes
            for intent in self.work.deletions
        )
