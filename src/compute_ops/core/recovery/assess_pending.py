#!/usr/bin/env python3
# Imported wherever an assessment stops with its recovery still installed.
"""Name what resumes it, unless a damaged record would only stop that again."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_prompt import forget_commands, resume_command
from compute_ops.core.recovery.assess_results import RecoveryPending, Stop

if TYPE_CHECKING:
    from compute_ops.core.recovery.assess_collect import Reading
    from compute_ops.core.recovery.assess_ports import AssessPorts
    from compute_ops.core.state.recovery import Recovery


def pending(
    ports: AssessPorts,
    stop: Stop,
    reason: str,
    recovery: Recovery | None,
    reading: Reading | None = None,
) -> RecoveryPending:
    """Keep the last typed findings beside the commands which can still help."""
    held, shown = ((), ()) if reading is None else (reading.blockers, reading.findings)
    step: tuple[str, ...] = ()
    gone: tuple[tuple[str, ...], ...] = ()
    if stop is not Stop.DAMAGED:
        step = resume_command(ports.tool, ports.config_file)
        gone = forget_commands(held + shown, ports.tool, ports.config_file)
    return RecoveryPending(
        stop=stop,
        reason=reason,
        next_step=step,
        recovery=recovery,
        blockers=held,
        findings=shown,
        forget_commands=gone,
    )
