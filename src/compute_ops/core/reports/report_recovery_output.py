#!/usr/bin/env python3
# Render the active restoration recovery prominently for both report formats.
"""Only assessment lifts the gate; every other repair is named as not doing so."""

from shlex import join
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_recovery_types import RecoveryReport
from compute_ops.core.reports.report_text import code, line_safe

if TYPE_CHECKING:
    from compute_ops.core.reports.report_recovery_types import (
        RecoveryNotice,
        ResolutionRow,
    )
    from compute_ops.core.reports.report_types import Report

LIMITS = (
    "Normal operation stays blocked and no rental or other new spending starts. "
    "Adopting, retaining, pinning, forgetting or deleting does not lift this; "
    "only a clean assessment does."
)


def notice_of(report: Report) -> RecoveryNotice | None:
    """Return the active recovery of a recovery report, else None."""
    return report.recovery if isinstance(report, RecoveryReport) else None


def resolutions_of(report: Report) -> tuple[ResolutionRow, ...]:
    """Return the recorded recovery actions of a recovery report, else none."""
    return report.resolutions if isinstance(report, RecoveryReport) else ()


def recovery_section(report: Report) -> str:
    """Show the installed snapshot and the exact command that reassesses it."""
    notice = notice_of(report)
    if notice is None:
        return ""
    gap = (
        " Outgoing state could not be fully inspected." if notice.inspection_gap else ""
    )
    return (
        "## Restoration recovery is active\n\n"
        f"Installed snapshot {line_safe(notice.snapshot_id)} at {notice.installed_at}."
        f"{gap}\n\n{LIMITS}\n\n"
        f"Reassess with {code(join(notice.resume))}."
    )


def recovery_object(report: Report) -> dict[str, object] | None:
    """Return the recovery notice as JSON, or null outside recovery."""
    notice = notice_of(report)
    if notice is None:
        return None
    return {
        "active": True,
        "snapshot_id": notice.snapshot_id,
        "installed_at": notice.installed_at,
        "inspection_incomplete": notice.inspection_gap,
        "resume_command": {"argv": list(notice.resume), "shell": join(notice.resume)},
        "note": LIMITS,
    }
