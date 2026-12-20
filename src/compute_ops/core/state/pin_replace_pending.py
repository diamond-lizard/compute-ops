#!/usr/bin/env python3
# Classify an explicit same-endpoint replacement in the existing pin schema.
"""Ordinary pin admission refuses this shape, so it remains recovery evidence."""

from typing import TYPE_CHECKING

from compute_ops.core.state.pins import host_key

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.pin_evidence import PendingPin
    from compute_ops.core.state.pins import HostKey


def replacing(db: sqlite3.Connection, pending: PendingPin) -> HostKey | None:
    """Return the recorded key an independent intent would replace in place.

    Only an independent intent for the recorded endpoint of the slot with a
    different fingerprint qualifies. Ordinary admission refuses that shape, so
    it can only come from an explicit replacement. None for any other intent.
    """
    request = pending.request
    if request.attempt_id is not None:
        return None
    saved = host_key(db, request.target.slot)
    if (
        saved is None
        or saved.file.target != request.target
        or saved.file.fingerprint == request.expected_fingerprint
    ):
        return None
    return saved
