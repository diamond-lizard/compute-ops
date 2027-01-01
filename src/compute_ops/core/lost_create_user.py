#!/usr/bin/env python3
# Imported by the shared-volume record: tell a lost create's instance from another.
"""Only the label sent for it can do so, and it authorises no delete."""

from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.volume_kept import released_label

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import DeletionPort
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.providers.base.identity import ResourceId


def lost_label(run: RentalRun, work: Cleanup) -> str | None:
    """Return the label sent for an instance whose ID is unknown, else None."""
    if (machine := work.instance) is not None:
        return None if machine.identity else machine.label
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        return released_label(db, work.op_id)


def foreign(port: DeletionPort, users: set[ResourceId], label: str) -> bool:
    """Say whether some user cannot be the instance sent with ``label``."""
    if len(users) != 1:
        return len(users) > 1
    (user,) = users
    return port.listed_label(user) != label
