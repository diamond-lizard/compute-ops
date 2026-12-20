#!/usr/bin/env python3
# Reserve a bootstrap's slot file, retiring the intent if the slot is occupied.
"""A reservation refused for an existing entry can never be resumed onto it."""

from typing import TYPE_CHECKING

from compute_ops.core.state.pin_evidence import PinFile
from compute_ops.core.state.pin_reserve import SlotOccupiedError, reserve_slot
from compute_ops.core.state.pin_settlement import settle_pin

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.pin_evidence import PendingPin


def reserve_or_close(run: RentalRun, pending: PendingPin) -> Path:
    """Create the slot file; if an entry exists, close the intent and refuse.

    Closing records no trust and leaves the entry untouched. The first-use
    opportunity stays consumed, so a rerun is refused when it tries to begin
    again and no connection ever accepts a key onto the entry that was found.
    """
    try:
        return reserve_slot(run.owner, pending)
    except SlotOccupiedError:
        target = pending.request.target
        at = run.clock()
        # "No key" evidence only closes the intent; nothing from the file is stored.
        with run.step(at) as db:
            settle_pin(db, run.proof, pending, PinFile(target, None), at)
        raise
