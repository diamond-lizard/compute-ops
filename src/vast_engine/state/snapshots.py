#!/usr/bin/env python3
# Bracket external observations with short, independent installation reads.
"""Never join provider results or pin evidence across installations."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from vast_engine.state import report_evidence as evidence
from vast_engine.state.database import snapshot
from vast_engine.state.installation import Installation, installation
from vast_engine.state.operation_observations import ObservedOperation, Outcome
from vast_engine.state.operation_probe import Liveness
from vast_engine.state.recovery import Recovery
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp, stamp


@dataclass(frozen=True, slots=True)
class LocalEvidence:
    """Local comparison facts, not permission to spend or trust an endpoint."""

    observed: Stamp
    bindings: evidence.Bindings
    pins: evidence.Digests

    def require_current(self, current: "LocalEvidence") -> None:
        """Discard stale evidence, including equal counters on distinct installs."""
        if self != current:
            message = "Installation or local evidence changed; refresh observations"
            raise StateError(message)


@dataclass(frozen=True, slots=True)
class ReportEvidence(LocalEvidence):
    """Include liveness in equality even when no revision changed."""

    operations: tuple[ObservedOperation, ...]
    archived: tuple[Outcome, ...]
    recovery: Recovery | None
    records: tuple[evidence.PinRecord, ...]

    def require_inspected(self) -> None:
        """Refuse unsafe inventory joins without discarding independent local facts."""
        if any(item.liveness is Liveness.UNKNOWN for item in self.operations):
            message = "Unknown operation activity; inspect state locks before joining"
            raise StateError(message)


def local_evidence(root: Path, slots: tuple[int, ...] = ()) -> LocalEvidence:
    """Read only the facts needed for local decisions, not a report."""
    with installation(root) as tree:
        with snapshot(tree.path) as db:
            observed = stamp(db)
            bindings = evidence.accounts(db)
        pins = tuple((slot, tree.pin(slot)) for slot in slots)
    return LocalEvidence(observed, bindings, pins)


def _probes(tree: Installation, frame: evidence.Frame) -> tuple[ObservedOperation, ...]:
    current = frame.observed.installation_id
    return tuple(ObservedOperation.inspect(tree, item, current) for item in frame.work)


def observe(root: Path, slots: tuple[int, ...] = ()) -> ReportEvidence:
    """Probe outside SQL and retry once with fresh facts after concurrent change."""
    with installation(root) as tree:
        frame = evidence.capture(tree, slots, None)
        items = _probes(tree, frame)
        latest = evidence.capture(tree, slots, frame)
        if latest != frame:
            items = _probes(tree, latest)
            evidence.recheck(tree, slots, latest)
    return ReportEvidence(
        latest.observed,
        latest.bindings,
        latest.pins,
        items,
        latest.archived,
        latest.recovery,
        latest.records,
    )


def bracket[T](
    root: Path,
    inventory: Callable[[ReportEvidence], T],
    *,
    slots: tuple[int, ...] = (),
) -> tuple[ReportEvidence, T]:
    """Return only consistent results; callers decide whether to refresh or stop."""
    before = observe(root, slots)
    before.require_inspected()
    result = inventory(before)
    before.require_current(observe(root, slots))
    return before, result
