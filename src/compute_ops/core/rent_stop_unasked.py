#!/usr/bin/env python3
# Imported by the rent's settlement: outcomes which ask nothing and free nothing.
"""The attempt stays as it is; the report says why and what to do."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.retry_quit_choice import Disposition, Outcome, unresolved

if TYPE_CHECKING:
    from compute_ops.core.retry_quit_state import Ticket

DAMAGED: Final = "compute-ops cannot release it because its record is damaged."


def unreleasable(ticket: Ticket, why: str = DAMAGED) -> Outcome:
    """Leave the attempt untouched and name the console, not a release command."""
    report = (
        f"Rental attempt {ticket.attempt_id} (label {ticket.label}) stays "
        f"unresolved and may still bill. {why} Check the Vast console for its label."
    )
    return Outcome(Disposition.UNRESOLVED, ticket.attempt_id, ticket.label, report)


def pressed(ticket: Ticket, command: str) -> Outcome:
    """Offer no retry after a Ctrl-C: nothing new may be rented as if unpressed."""
    kept = unresolved(ticket, command)
    report = f"{kept.report} No retry is offered, because Ctrl-C was pressed."
    return replace(kept, report=report)
