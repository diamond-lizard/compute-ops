#!/usr/bin/env python3
# Imported by rent preparation: how to release each unresolved creation.
"""Every unresolved attempt is named, of an instance or of a volume."""

from typing import TYPE_CHECKING

from compute_ops.core.release_line import release_line
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.unresolved_attempts import unresolved_creations

if TYPE_CHECKING:
    from compute_ops.core.rent_report import Prior
    from compute_ops.core.state_access import StateAccess


def release_advice(access: StateAccess, prior: Prior) -> tuple[str, ...]:
    """Name the releasing command for each attempt which stops this rental."""
    if not prior.recovery.unresolved:
        return ()
    with installation(access.root) as tree, snapshot(tree) as db:
        attempts = unresolved_creations(db)
    command = access.tool.command_name
    return tuple(release_line(found, kind, command) for found, kind in attempts)
