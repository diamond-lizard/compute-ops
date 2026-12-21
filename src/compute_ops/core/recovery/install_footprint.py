#!/usr/bin/env python3
# Capture the destination footprint a restoration decision is bound to; never run.
"""Layout and file metadata only; the readable stamp stays the database's proof."""

from typing import TYPE_CHECKING

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.layout import Status
from compute_ops.core.state.restore_destination import (
    capture_destination,
    describe_uninspected,
)
from compute_ops.core.state.restore_separation import require_separate_active

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_types import Outgoing
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.publication_context import Destination, Storage
    from compute_ops.core.state.restore_witness import Uninspected


def capture_footprint(
    owner: WriterLock, storage: Storage, outgoing: Outgoing
) -> tuple[Uninspected | None, Destination | None]:
    """Describe the outgoing mapping once, under one short shared guard.

    A managed tree is checked for aliases and bound by its inode, marker and
    receipt; one without a readable stamp also gets its shown witness. A lost
    tree keeps its prior receipt. An absent one has no guard to capture under.
    """
    if outgoing.status is Status.ABSENT:
        return None, None
    managed = outgoing.status is Status.MANAGED
    stamp = outgoing.exposure.stamp
    with installation_guard(owner.root) as guard:
        require_separate_active(guard, storage)
        shown = describe_uninspected(guard) if managed and stamp is None else None
        return shown, capture_destination(guard, stamp, acknowledged=shown)
