#!/usr/bin/env python3
# Require the recorded instance behind a pin slot before any pin evidence is used.
"""A slot is valid only for the instance it was reserved for."""

from typing import TYPE_CHECKING

from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.pin_evidence import PinTarget
    from compute_ops.core.state.resources import Resource


def require_instance(db: sqlite3.Connection, target: PinTarget) -> Resource:
    """Reject orphaned slots and identifiers reassigned to another instance."""
    record = recorded(db, target.instance, ResourceKind.INSTANCE)
    if record is None or record.slot != target.slot:
        message = "No recorded instance for this pin slot"
        raise StateError(message)
    return record
