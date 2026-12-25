#!/usr/bin/env python3
# Run one assessment of an installed snapshot around at most one question.
"""The writer covers each whole assessment; the question holds nothing."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_collect import Reading
from compute_ops.core.recovery.assess_finish import durable
from compute_ops.core.recovery.assess_locked import first_pass, second_pass
from compute_ops.core.recovery.assess_prompt import FindingsPrompt, forget_commands
from compute_ops.core.recovery.assess_results import Progress, Stop
from compute_ops.core.state.damaged_record import DamagedRecordError
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.assess_ports import AssessPorts
    from compute_ops.core.recovery.assess_results import ResumeResult

INTERRUPTED = "The assessment was interrupted"
DECLINED = "The findings were not acknowledged"


def _accepted(ports: AssessPorts, shown: Reading) -> bool:
    gone = forget_commands(shown.findings, ports.tool, ports.config_file)
    prompt = FindingsPrompt(
        recovery=shown.recovery, findings=shown.findings, forget_commands=gone
    )
    try:
        return ports.confirm.findings(prompt) is True
    except EOFError:
        return False


def _run(root: Path, ports: AssessPorts, progress: Progress) -> ResumeResult:
    with writer(root) as owner:
        shown = first_pass(owner, ports, progress)
    if not isinstance(shown, Reading):
        return shown
    if not _accepted(ports, shown):
        return durable(root, ports, progress, Stop.DECLINED, DECLINED)
    with writer(root) as owner:
        return second_pass(owner, ports, progress, shown)


def assess(root: Path, ports: AssessPorts, expected: str | None) -> ResumeResult:
    """Assess the pending recovery, fenced to ``expected`` when it is known.

    Programming errors propagate. State failures and a keyboard interrupt are
    settled from the durable gate.
    """
    progress = Progress(expected)
    try:
        return _run(root, ports, progress)
    except KeyboardInterrupt:
        return durable(root, ports, progress, Stop.INTERRUPTED, INTERRUPTED)
    except DamagedRecordError as error:
        return durable(root, ports, progress, Stop.DAMAGED, str(error))
    except StateError as error:
        return durable(root, ports, progress, Stop.FAILED, str(error))
    except (OSError, sqlite3.Error) as error:
        reason = f"Cannot access local state safely ({type(error).__name__})"
        return durable(root, ports, progress, Stop.FAILED, reason)
