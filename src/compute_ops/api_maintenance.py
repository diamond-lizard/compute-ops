#!/usr/bin/env python3
# Imported through compute_ops.maintenance: reassess a restored installation.
"""Give the recovery assessment this session's read-only account inventory."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_ports import AssessPorts
from compute_ops.core.recovery.resume_run import resume_recovery as resume_assessment
from compute_ops.providers.vast.report_inventory import report_inventory

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.api_types import VastSession
    from compute_ops.core.recovery.assess_ports import FindingsPrompter
    from compute_ops.core.recovery.assess_results import ResumeResult


def assessment_ports(
    session: VastSession, confirm: FindingsPrompter, config_file: Path | None
) -> AssessPorts:
    """Wire one assessment over the session's account, clock and identity."""
    local = session.local
    return AssessPorts(
        scopes=(report_inventory(session.client, session.verify),),
        confirm=confirm,
        clock=local.clock,
        tool=local.tool,
        config_file=config_file,
    )


def resume_recovery(
    session: VastSession,
    confirm: FindingsPrompter,
    config_file: Path | None = None,
) -> ResumeResult:
    """Assess a pending restoration again; nothing is installed or remediated.

    ``confirm`` is asked to acknowledge findings. ``config_file`` only appears
    in the follow-up commands the result suggests.
    """
    ports = assessment_ports(session, confirm, config_file)
    return resume_assessment(session.local.root, ports)
