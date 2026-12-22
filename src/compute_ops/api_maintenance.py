#!/usr/bin/env python3
# Imported through compute_ops.maintenance: reassess and migrate state.
"""Wire recovery assessment to a session; migration stays strictly local."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_ports import AssessPorts
from compute_ops.core.recovery.resume_run import resume_recovery as resume_assessment
from compute_ops.core.state.migration import MigrationResult
from compute_ops.core.state.migration import migrate_state as migrate_local
from compute_ops.core.state.migration_preview import MigrationPreview
from compute_ops.providers.vast.report_inventory import report_inventory

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.api_types import VastSession
    from compute_ops.core.recovery.assess_ports import FindingsPrompter
    from compute_ops.core.recovery.assess_results import ResumeResult
    from compute_ops.core.state.pin_files import Reader

type MigrationConfirm = Callable[[MigrationPreview], bool]
"""Return True to migrate exactly what the preview describes."""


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


def migrate_state(
    root: Path, confirm: MigrationConfirm, reader: Reader
) -> MigrationResult:
    """Upgrade an existing state area after a verified backup, if asked to.

    Local only: no account, session or provider is involved. The outcome is
    ``absent``, ``current``, ``declined`` or ``migrated``. ``confirm`` is asked
    only when there is an upgrade, with no writer lock held. A schema version
    this release cannot upgrade raises ``StateError`` and changes nothing.
    """
    return migrate_local(root, confirm, reader)
