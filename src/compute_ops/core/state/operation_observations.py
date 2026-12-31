#!/usr/bin/env python3
# Distinguish normal active gaps from independent evidence in both reports.
"""Only exact, currently executing targets can explain transient inventory gaps."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

from compute_ops.core.state.attempts import Attempt, AttemptStatus
from compute_ops.core.state.operation_probe import Liveness, LockProbe
from compute_ops.core.state.unproven_ids import unproven_id

if TYPE_CHECKING:
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.operation_outcome import Outcome
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.providers.base.identity import ResourceId, ResourceKind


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
            and unproven_id(attempt) in (None, identity.native_id)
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
