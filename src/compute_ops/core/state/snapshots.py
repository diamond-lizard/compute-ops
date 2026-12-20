#!/usr/bin/env python3
# Bracket external observations with short, independent installation reads.
"""Never join provider results or pin evidence across installations."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state import report_evidence as evidence
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_probe import Liveness, LockProbe, probe
from compute_ops.core.state.report_frames import settled
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.local_inventory import Inventory
    from compute_ops.core.state.operation_observations import ObservedOperation
    from compute_ops.core.state.operation_outcome import Outcome
    from compute_ops.core.state.recovery import Recovery


@dataclass(frozen=True, slots=True)
class LocalEvidence:
    """Local comparison facts, not permission to spend or trust an endpoint."""

    observed: Stamp
    bindings: evidence.Bindings
    pins: evidence.Digests

    def require_current(self, current: LocalEvidence) -> None:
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
    inventory: Inventory

    def require_inspected(self) -> None:
        """Refuse unsafe inventory joins without discarding independent local facts."""
        if any(item.liveness is Liveness.UNKNOWN for item in self.operations):
            message = "Unknown operation activity; inspect state locks before joining"
            raise StateError(message)


def local_evidence(root: Path, slots: tuple[int, ...] = ()) -> LocalEvidence:
    """Read only the facts needed for local decisions, not a report."""
    with installation(root) as tree:
        with snapshot(tree) as db:
            observed = stamp(db)
            bindings = evidence.accounts(db)
        pins = tuple((slot, tree.pin(slot)) for slot in slots)
    return LocalEvidence(observed, bindings, pins)


def observe(
    root: Path,
    slots: tuple[int, ...] = (),
    *,
    probe_lock: LockProbe = probe,
) -> ReportEvidence:
    """Probe outside SQL and retry once with fresh facts after concurrent change."""
    with installation(root) as tree:
        latest, items = settled(tree, slots, probe_lock)
    return ReportEvidence(
        latest.observed,
        latest.bindings,
        latest.pins,
        items,
        latest.archived,
        latest.recovery,
        latest.records,
        latest.inventory,
    )
