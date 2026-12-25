#!/usr/bin/env python3
# Assess and complete recovery while the caller holds the writer; never run.
"""Completion commits only for the assessment taken under this same ownership."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_collect import Reading, collect
from compute_ops.core.recovery.assess_finish import outcome_of
from compute_ops.core.recovery.assess_pending import pending
from compute_ops.core.recovery.assess_results import RecoveryComplete, Stop
from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import installation
from compute_ops.core.state.recovery_assessment import complete_recovery
from compute_ops.core.state.recovery_snapshot import read_gate

if TYPE_CHECKING:
    from compute_ops.core.recovery.assess_ports import AssessPorts
    from compute_ops.core.recovery.assess_results import Progress, ResumeResult
    from compute_ops.core.state.locks import WriterLock

CHANGED = "The assessment changed after it was shown; review it and resume"


def _blocked(reading: Reading) -> str:
    named = {f"{f.code.value} ({f.provider or 'local'})" for f in reading.blockers}
    return f"Recovery is blocked: {', '.join(sorted(named))}"


def _commit(
    owner: WriterLock,
    ports: AssessPorts,
    progress: Progress,
    reading: Reading,
    shown: Reading | None,
) -> RecoveryComplete:
    at = ports.clock()
    accepted = None if shown is None else shown.evidence
    with (
        installation(owner.root, owner) as tree,
        connection(tree.path, tree) as db,
    ):
        complete_recovery(db, reading.evidence, at, acknowledged=accepted)
        progress.committed = reading.findings
    return RecoveryComplete(
        installation_id=reading.recovery.current.installation_id,
        acknowledged=reading.findings,
        inspection_gap=reading.recovery.inspection_gap,
        by_this_call=True,
    )


def _fresh(
    owner: WriterLock, ports: AssessPorts, progress: Progress
) -> Reading | ResumeResult:
    """Fence the installation before any provider read."""
    gate = read_gate(owner.root)
    settled = outcome_of(gate, ports, progress)
    if settled is not None:
        return settled
    progress.installation_id = gate.installation_id
    progress.reading = collect(owner.root, ports)
    return progress.reading


def first_pass(
    owner: WriterLock, ports: AssessPorts, progress: Progress
) -> Reading | ResumeResult:
    """Block or complete at once; return the reading only if it needs an answer."""
    found = _fresh(owner, ports, progress)
    if not isinstance(found, Reading):
        return found
    if found.blockers:
        reason = _blocked(found)
        return pending(ports, Stop.BLOCKED, reason, found.recovery, found)
    if found.findings:
        return found
    return _commit(owner, ports, progress, found, None)


def second_pass(
    owner: WriterLock, ports: AssessPorts, progress: Progress, shown: Reading
) -> ResumeResult:
    """Complete only if a fresh assessment equals the acknowledged one."""
    found = _fresh(owner, ports, progress)
    if not isinstance(found, Reading):
        return found
    if not found.matches(shown):
        return pending(ports, Stop.CHANGED, CHANGED, found.recovery, found)
    return _commit(owner, ports, progress, found, shown)
