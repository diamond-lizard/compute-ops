#!/usr/bin/env python3
# Imported by the cleanup gate: the label lookup behind a speculative volume delete.
"""An instance with no known ID needs a negative observation made at this state."""

from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.core.state.deletion_types import TargetCheck


def check_lookup(db: sqlite3.Connection, work: Cleanup, check: TargetCheck) -> None:
    """Demand a new complete negative observation before each speculative cleanup."""
    instance = work.instance
    if not instance or instance.identity is not None:
        return
    evidence = check.negative
    if (
        evidence is None
        or evidence.attempt_id != instance.attempt_id
        or evidence.label != instance.label
        or evidence.observed != stamp(db)
    ):
        message = "Recheck the unresolved instance label before volume cleanup"
        raise StateError(message)
