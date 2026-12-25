#!/usr/bin/env python3
# Restore a verified backup and assess it at once; the public library call.
"""Installation and assessment keep separate consent, outcomes and ownership."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_finish import durable
from compute_ops.core.recovery.assess_pending import pending
from compute_ops.core.recovery.assess_results import Progress, Stop
from compute_ops.core.recovery.assess_run import INTERRUPTED, assess
from compute_ops.core.recovery.install_published import (
    Installed,
    InstalledDisposalPending,
)
from compute_ops.core.recovery.install_run import install_snapshot
from compute_ops.core.recovery.restore_results import Restored

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.assess_ports import AssessPorts
    from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
    from compute_ops.core.recovery.install_results import InstallResult
    from compute_ops.core.recovery.restore_results import RestoreResult


def _assessed(root: Path, found: InstallResult, ports: AssessPorts) -> RestoreResult:
    if isinstance(found, Installed):
        installed = found.stamp.installation_id
        return Restored(found, assess(root, ports, installed))
    if isinstance(found, InstalledDisposalPending):
        reason = (
            f"Installed, but disposal of the superseded tree at {found.stage} is "
            "unfinished; inspect it before resuming"
        )
        return Restored(found, pending(ports, Stop.DISPOSAL_PENDING, reason, None))
    return found


def restore_state(
    request: RestoreInput, install: InstallPorts, assessment: AssessPorts
) -> RestoreResult:
    """Install the named backup, then assess exactly that installation.

    A clean assessment completes under the restoration consent. Unfinished
    disposal refuses normal state access, so it is reported without assessment.
    A keyboard interrupt after the install result is known is settled from the
    gate; one raised inside installation propagates.
    """
    found: InstallResult | None = None
    try:
        found = install_snapshot(request, install)
        return _assessed(request.root, found, assessment)
    except KeyboardInterrupt:
        if not isinstance(found, Installed):
            raise
        progress = Progress(found.stamp.installation_id)
        stop = Stop.INTERRUPTED
        left = durable(request.root, assessment, progress, stop, INTERRUPTED)
        return Restored(found, left)
