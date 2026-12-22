#!/usr/bin/env python3
# Derive an outcome from the durable installation and gate; never run.
"""Success is claimed only from a committed completion that was read or returned."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_prompt import forget_commands, resume_command
from compute_ops.core.recovery.assess_results import (
    NoRecovery,
    RecoveryComplete,
    RecoveryPending,
    RecoverySuperseded,
    Stop,
)
from compute_ops.core.state.recovery_snapshot import publication_evidence, read_gate
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.assess_collect import Reading
    from compute_ops.core.recovery.assess_ports import AssessPorts
    from compute_ops.core.recovery.assess_results import Progress, ResumeResult
    from compute_ops.core.state.recovery import Recovery
    from compute_ops.core.state.recovery_snapshot import Gate


def pending(
    ports: AssessPorts,
    stop: Stop,
    reason: str,
    recovery: Recovery | None,
    reading: Reading | None = None,
) -> RecoveryPending:
    """Keep the last typed findings beside the exact resume command."""
    findings = () if reading is None else reading.findings
    return RecoveryPending(
        stop=stop,
        reason=reason,
        next_step=resume_command(ports.tool, ports.config_file),
        recovery=recovery,
        blockers=() if reading is None else reading.blockers,
        findings=findings,
        forget_commands=forget_commands(findings, ports.tool, ports.config_file),
    )


def outcome_of(
    gate: Gate, ports: AssessPorts, progress: Progress
) -> ResumeResult | None:
    """Return None only while the expected recovery is still active."""
    expected = progress.installation_id
    if expected is not None and expected != gate.installation_id:
        step = resume_command(ports.tool, ports.config_file)
        return RecoverySuperseded(
            installation_id=expected, current=gate.pending, next_step=step
        )
    if gate.pending is not None:
        return None
    if expected is None or not gate.completed:
        return NoRecovery(reason="No incomplete restoration to resume")
    seen = progress.reading
    return RecoveryComplete(
        installation_id=expected,
        acknowledged=progress.committed or (),
        by_this_call=progress.committed is not None,
        inspection_gap=None if seen is None else seen.recovery.inspection_gap,
    )


def _unread(
    root: Path, ports: AssessPorts, progress: Progress, stop: Stop, reason: str
) -> ResumeResult:
    seen = publication_evidence(root)
    if seen.disposal is not None:
        stop, reason = Stop.DISPOSAL_PENDING, seen.disposal
    elif progress.installation_id is not None:
        reason = f"{reason}; recovery state could not be read"
    elif seen.absent:
        return NoRecovery(reason="No incomplete restoration to resume")
    else:
        unknown = f"{reason}; cannot determine whether a restore is installed"
        return NoRecovery(reason=unknown, determined=False)
    return pending(ports, stop, reason, None, progress.reading)


def durable(
    root: Path, ports: AssessPorts, progress: Progress, stop: Stop, reason: str
) -> ResumeResult:
    """Settle a stopped assessment from the gate as it is now."""
    try:
        gate = read_gate(root)
    except StateError, OSError, sqlite3.Error:
        return _unread(root, ports, progress, stop, reason)
    settled = outcome_of(gate, ports, progress)
    if settled is not None:
        return settled
    return pending(ports, stop, reason, gate.pending, progress.reading)
