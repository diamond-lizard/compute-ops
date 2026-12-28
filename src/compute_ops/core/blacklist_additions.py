#!/usr/bin/env python3
# Imported by the blacklist workflows to check an add and to build its entries.
"""Everything refused here is refused before any state is opened."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.blacklist_types import (
    BlacklistEntry,
    Machine,
    require_provider_name,
)

if TYPE_CHECKING:
    from compute_ops.core.state.machine_ids import MachineIds

NO_REASON: Final = "No reason was given"


def checked_addition(provider: str, machine_ids: MachineIds, reason: str | None) -> str:
    """Return the reason to record for an add which may go ahead.

    A blank reason, too many machines or an unusable provider name raise
    ``ValueError``.
    """
    require_provider_name(provider)
    machine_ids.require_addable()
    if reason is None:
        return NO_REASON
    if not reason.strip():
        message = "A blacklist reason cannot be blank"
        raise ValueError(message)
    return reason


def operator_entries(
    provider: str, machine_ids: MachineIds, added_at: int, reason: str
) -> tuple[BlacklistEntry, ...]:
    """Return the operator's entries, all with the same time and reason."""
    return tuple(
        BlacklistEntry(
            machine=Machine(provider, number), added_at=added_at, reason=reason
        )
        for number in machine_ids
    )
