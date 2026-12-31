#!/usr/bin/env python3
# Find unfinished work and unretired authority in every recorded operation.
"""Retirement ends an operation, not its unresolved create or pin change."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_types import Code, Finding
from compute_ops.core.reports.resource_keys import key_of
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.core.state.local_inventory import SlotState
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.unproven_ids import unproven_id
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.recovery.assess_coverage import Observed
    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.operation_observations import ObservedOperation
    from compute_ops.core.state.snapshots import ReportEvidence

_OPEN = (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR)
_UNFINISHED = {
    Liveness.ACTIVE: Code.ACTIVE_OPERATION,
    Liveness.UNKNOWN: Code.UNKNOWN_OPERATION,
    Liveness.INACTIVE: Code.UNFINISHED_OPERATION,
}


def _unresolved(attempt: Attempt) -> Finding:
    native = unproven_id(attempt)
    return Finding(
        code=Code.UNRESOLVED_CREATION,
        provider=attempt.provider,
        kind=attempt.quote.kind,
        ref=None if native is None else ResourceId(attempt.provider, native),
        attempt_id=attempt.attempt_id,
        operation_id=attempt.op_id,
        label=attempt.label,
    )


def _authority(intent: Deletion, installation: str) -> Iterator[Finding]:
    """Block on an instruction that is neither retired nor settled."""
    if intent.retired_at is not None or intent.resolved_at is not None:
        return
    named = Finding.target(Code.PENDING_DELETION, intent.kind, intent.identity)
    base = replace(named, operation_id=intent.op_id)
    if intent.outcome is DeleteOutcome.PENDING:
        yield base
    if intent.issued.installation_id != installation:
        yield replace(base, code=Code.UNRETIRED_AUTHORITY)


def _work(item: ObservedOperation, installation: str) -> Iterator[Finding]:
    work, outcome = item.work, item.work.outcome
    if code := _UNFINISHED.get(item.liveness):
        found = Finding(code=code, provider=outcome.provider, detail=outcome.stage)
        yield replace(found, operation_id=outcome.op_id)
    yield from (_unresolved(a) for a in work.attempts if a.status in _OPEN)
    for intent in work.deletions:
        yield from _authority(intent, installation)


def _pins(evidence: ReportEvidence) -> Iterator[Finding]:
    """Block on a pin file change that was started and never settled."""
    slots = evidence.inventory.slots
    removing = (row.instance for row in slots if row.state is SlotState.REMOVING)
    pending = evidence.inventory.facts.pending_pins
    for instance in dict.fromkeys((*pending, *removing)):
        yield Finding.target(Code.PENDING_PIN_CHANGE, ResourceKind.INSTANCE, instance)


type Asked = dict[Key, list[tuple[Deletion, bool]]]


def requests_by_target(evidence: ReportEvidence, observed: Observed) -> Asked:
    """Keep unresolved requests, and exhausted ones whose target is still listed."""
    found: Asked = {}
    pairs = ((o.work, d) for o in evidence.operations for d in o.work.deletions)
    for work, intent in pairs:
        key = key_of(intent.identity, intent.kind)
        exhausted = intent.outcome is DeleteOutcome.EXHAUSTED
        if intent.resolved_at is None or (exhausted and key in observed.rows):
            unsure = intent.in_flight or intent.delete_id in work.uncertain_deletes
            found.setdefault(key, []).append((intent, unsure))
    return found


def history_findings(evidence: ReportEvidence) -> Iterator[Finding]:
    """Read every current operation, terminal ones included."""
    for item in evidence.operations:
        yield from _work(item, evidence.observed.installation_id)
    yield from _pins(evidence)
