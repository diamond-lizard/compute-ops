#!/usr/bin/env python3
# Judge recorded, started and deletion targets against what is listed now.
"""A live target may still be deleted by an earlier request; nothing is cancelled."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_history import requests_by_target
from compute_ops.core.recovery.assess_types import Code, Finding
from compute_ops.core.reports.resource_keys import key_of
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.recovery.assess_coverage import Observed
    from compute_ops.core.recovery.assess_types import Installed
    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.snapshots import ReportEvidence


def _live(
    base: Finding, asked: list[tuple[Deletion, bool]], *, stranded: bool
) -> Iterator[Finding]:
    old = [
        (intent, risk)
        for intent, risk in asked
        if intent.retired_at is not None or intent.outcome is not DeleteOutcome.PENDING
    ]
    if old:
        spent = any(i.outcome is DeleteOutcome.EXHAUSTED for i, _ in old)
        yield replace(
            base,
            code=Code.SURVIVING_TARGET,
            detail="exhausted" if spent else "retired",
            may_take_effect=any(risk for _, risk in old),
        )
    elif stranded:
        yield replace(base, code=Code.STRANDED_VOLUME)


def exposure_findings(snapshot: Installed, observed: Observed) -> Iterator[Finding]:
    """Report disappearances, survivors and targets that cannot be verified."""
    evidence = snapshot.inventory.evidence
    asked = requests_by_target(evidence, observed)
    # Retention leaves storage exposed, so a retained volume is disclosed too.
    stranded = {key_of(v, ResourceKind.VOLUME) for v in snapshot.retired_volumes}
    held = {
        key_of(r.target.identity, r.target.kind) for r in evidence.inventory.resources
    }
    for key in sorted(held | asked.keys() | stranded):
        provider, kind, native = key
        ref = ResourceId(provider, native)
        base = Finding.target(Code.UNVERIFIED_TARGET, kind, ref)
        state = observed.presence(key)
        if state is Presence.UNKNOWN:
            yield base
        elif state is Presence.ABSENT:
            cause = "after_destroy" if key in asked else "unexpected"
            yield replace(base, code=Code.DISAPPEARED, detail=cause)
        else:
            yield from _live(base, asked.get(key, []), stranded=key in stranded)


def _recorded_removal(key: Key, facts: Readiness, evidence: ReportEvidence) -> bool:
    """Only the state's own evidence of removal counts, never a listing alone."""
    gone = (DeleteOutcome.DELETED, DeleteOutcome.GONE, DeleteOutcome.FORGOTTEN)
    intents = (d for item in evidence.operations for d in item.work.deletions)
    settled = any(
        key_of(d.identity, d.kind) == key and d.outcome in gone for d in intents
    )
    return settled or not any(
        r.attempt_id == facts.attempt_id and r.target.identity == facts.instance
        for r in evidence.inventory.resources
    )


def readiness_findings(
    evidence: ReportEvidence, observed: Observed
) -> Iterator[Finding]:
    """Waive a startup gap only by explicit retention or verified removal."""
    for facts in (item.work.startup for item in evidence.operations):
        if facts is None or facts.ready:
            continue
        kept = any(
            k.attempt_id == facts.attempt_id
            and k.ref == facts.instance
            and k.retained_at is not None
            for k in evidence.inventory.facts.retained
        )
        key = key_of(facts.instance, ResourceKind.INSTANCE)
        absent = observed.presence(key) is Presence.ABSENT
        if not kept and not (absent and _recorded_removal(key, facts, evidence)):
            code = Code.INCOMPLETE_READINESS
            base = Finding.target(code, ResourceKind.INSTANCE, facts.instance)
            yield replace(base, attempt_id=facts.attempt_id, operation_id=facts.op_id)
