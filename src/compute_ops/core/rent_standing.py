#!/usr/bin/env python3
# Imported by reports of earlier rentals: say why no delete may yet be advised.
"""Read only: a rental proven ready, or which may yet be, gets no delete command."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.state.cleanup import key_unchecked
from compute_ops.core.state.readiness import readiness

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.cleanup_state import Cleanup


def undecided(command: str) -> str:
    """Say why a rental whose host key write is pending gets no delete command."""
    return (
        "  whether this rental is ready is undecided while its host key write is "
        f"pending, so no delete command is given; check `{command} status` and the "
        "Vast console"
    )


def held_back(db: sqlite3.Connection, work: Cleanup, command: str) -> str:
    """Return the line which replaces the delete advice, or nothing."""
    machine = work.instance
    if machine is None or machine.identity is None:
        return ""
    if machine.gone or machine.forgotten:
        return ""
    facts = readiness(db, machine.attempt_id)
    if facts.ready:
        return (
            f"  instance {qualified(machine.identity)} is recorded as ready: this "
            "rental is kept, not cleaned up, and may be billing; no delete command "
            "is given"
        )
    if work.policy == "eligible" and key_unchecked(db, facts):
        return undecided(command)
    return ""
