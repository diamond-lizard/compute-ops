#!/usr/bin/env python3
# Imported by rent preparation: finish or recheck what earlier runs left behind.
"""Borrow the caller's writer; nothing here asks anybody anything."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.rent_report import Prior
from compute_ops.core.rental_recovery import recover_rentals
from compute_ops.core.rental_recovery_report import Recovery
from compute_ops.core.stopped_work import done_before, noting

if TYPE_CHECKING:
    from compute_ops.core.rent_types import Preflight
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess


def earlier(owner: WriterLock, access: StateAccess, ports: Preflight) -> Prior:
    """Resume ordinary deletions, then recheck earlier rentals, under the writer."""
    shown = ports.recovery.progress
    deletions = resume_interrupted(owner, access, ports.resolve, ports.sleep, shown)
    with noting(lambda: done_before(Prior(deletions, Recovery(), access.tool))):
        recovery = recover_rentals(owner, access, ports.recovery)
    return Prior(deletions, recovery, access.tool)
