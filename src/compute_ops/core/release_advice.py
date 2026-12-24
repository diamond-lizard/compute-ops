#!/usr/bin/env python3
# Imported by rent preparation: how to release an unresolved instance creation.
"""Only instance attempts are named; releasing a volume attempt is refused."""

from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.unrecorded_instances import unresolved_instances

if TYPE_CHECKING:
    from compute_ops.core.rent_report import Prior
    from compute_ops.core.state_access import StateAccess


def release_advice(access: StateAccess, prior: Prior) -> tuple[str, ...]:
    """Name the releasing command for each attempt which stops this rental."""
    if not prior.recovery.unresolved:
        return ()
    with installation(access.root) as tree, snapshot(tree) as db:
        attempts = unresolved_instances(db)
    command = access.tool.command_name
    return tuple(
        f"For the instance creation of attempt {attempt}: '{command} forget "
        f"--rental-attempt {attempt}' releases it once complete listings show "
        "nothing with its label"
        for attempt in attempts
    )
