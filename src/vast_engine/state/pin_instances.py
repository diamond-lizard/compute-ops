#!/usr/bin/env python3
# Require the recorded instance behind a pin slot before any pin evidence is used.
"""A slot is valid only for the instance it was reserved for."""

from typing import TYPE_CHECKING

from vast_engine.identity import ResourceKind
from vast_engine.state.resources import recorded
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3

    from vast_engine.state.pin_evidence import PinTarget
    from vast_engine.state.resources import Resource


def require_instance(db: sqlite3.Connection, target: PinTarget) -> Resource:
    """Reject orphaned slots and identifiers reassigned to another instance."""
    record = recorded(db, target.instance, ResourceKind.INSTANCE)
    if record is None or record.slot != target.slot:
        message = "No recorded instance for this pin slot"
        raise StateError(message)
    return record
