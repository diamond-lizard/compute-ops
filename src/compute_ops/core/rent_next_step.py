#!/usr/bin/env python3
# Imported by rent_stop: what to do about a create left unresolved with no ticket.
"""Read only: nothing is released, and nothing unidentified is named to delete."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import destroy_command, what
from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.rent_readable import release_or_console
from compute_ops.core.rental_resource_report import Holding
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.unresolved_attempts import unresolved_creations
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.state_access import StateAccess

_LOOK: Final = {
    ResourceKind.INSTANCE: (
        "search the Vast console for an instance with label {}, including stopped ones"
    ),
    ResourceKind.VOLUME: (
        "check your volumes in the Vast console, which may not show label {}"
    ),
}


def _attempt(root: Path, label: str) -> str | None:
    """Find the unresolved attempt which sent this label; a failed read is raised."""
    with installation(root) as tree, snapshot(tree) as db:
        found = (attempt_id for attempt_id, _ in unresolved_creations(db))
        return next((i for i in found if read_attempt(db, i).label == label), None)


def _release(
    access: StateAccess, delivery: Delivery, kind: ResourceKind, label: str
) -> str:
    """Name how the attempt is released, or why no command can be named."""
    try:
        held = delivery.unresolved
        found = held.attempt_id if held else _attempt(access.root, label)
    except Exception as error:  # noqa: BLE001 - the delivery report must survive
        why = "compute-ops could not read its record, so it names no release command."
        return f" {reason(error)}. {why}"
    return "" if found is None else f" {release_or_console(access, found, kind)}"


def next_step(access: StateAccess, delivery: Delivery) -> str | None:
    """Word the one next step for an unresolved create; None where there is none.

    A listed resource which was not adopted is named with the command removing it.
    """
    unsure = (r for r in delivery.resources if r.holding is Holding.UNRESOLVED)
    if (report := next(unsure, None)) is None or report.label is None:
        return None
    command = access.tool.command_name
    said = (
        f"Next step: {_LOOK[report.kind].format(report.label)}. `{command} status` "
        f"and `{command} reconcile` show what is recorded and listed, and change "
        "nothing."
    )
    late = None if delivery.cleanup is None else delivery.cleanup.late
    if late is not None:
        target = Target(late.identity, late.kind)
        said = (
            f"{said} To remove {what(target)}, listed with that label, run "
            f"`{destroy_command(target, command)}`."
        )
    return f"{said}{_release(access, delivery, report.kind, report.label)}"
