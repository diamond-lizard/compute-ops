#!/usr/bin/env python3
# Imported by compute_ops.core.state.publication where state is already there.
"""Check existing state for the proven account; nothing is written to it."""

from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    from compute_ops.core.state.blacklist_types import BlacklistEntry
    from compute_ops.core.state.installation_guard import Guard
    from compute_ops.providers.base.verified_account import VerifiedAccount


class StatePresentError(StateError):
    """State was already there, so the entries for new state were not written."""


def existing_state(
    guard: Guard, proof: VerifiedAccount, entries: tuple[BlacklistEntry, ...]
) -> Stamp:
    """Return the stamp; with ``entries``, say instead that they were not written."""
    with guarded_installation(guard) as active, snapshot(active) as db:
        verify_account(db, proof)
        require_normal(db)
        found = stamp(db)
    if entries:
        message = f"State already exists at {guard.root}; the entries were not written"
        raise StatePresentError(message)
    return found
