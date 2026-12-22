#!/usr/bin/env python3
# Resume an incomplete restoration without its backup; the public library call.
"""It never installs, replays or remediates; only assessment lifts the gate."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_run import assess

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.assess_ports import AssessPorts
    from compute_ops.core.recovery.assess_results import ResumeResult


def resume_recovery(root: Path, ports: AssessPorts) -> ResumeResult:
    """Freshly assess the installed snapshot; refuse if no recovery is pending."""
    return assess(root, ports, None)
