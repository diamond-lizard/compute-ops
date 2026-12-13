"""Recording an attempt to create a vast.ai resource, before it is attempted.

Creating an instance or a volume costs real money the moment it succeeds, so an
attempt is written down before the call is made and only marked confirmed once
it plainly succeeded. If the outcome is ever unclear afterwards --- most often
because a connection was lost at exactly the wrong moment --- the attempt's own
identifier can be searched for on vast.ai to find out what really happened,
rather than blindly creating something a second time and paying twice.
"""

import uuid
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from vast_engine.labels import build_label
from vast_engine.record_store import read_record, save_record
from vast_engine.state_records import AttemptRecord, AttemptStatus


class UnknownAttemptError(Exception):
    """Raised when an attempt identifier has no corresponding record."""

    def __init__(self, attempt_id: str) -> None:
        """Record which attempt could not be found."""
        self.attempt_id = attempt_id
        message = f"no record of attempt {attempt_id}"
        super().__init__(message)


def new_attempt_id() -> str:
    """Return an identifier unique across both workflows and across machines.

    Uniqueness cannot be merely per-workflow: the identifier ends up in a label
    on vast.ai, where it is the only thing telling one attempt's resources apart
    from another's.
    """
    return uuid.uuid4().hex


def begin_attempt(state_dir: Path, resource_kind: str) -> AttemptRecord:
    """Record an unconfirmed attempt, and return it, before anything is created."""
    attempt_id = new_attempt_id()
    record = AttemptRecord(
        attempt_id=attempt_id,
        resource_kind=resource_kind,
        label=build_label(attempt_id),
        status=AttemptStatus.UNCONFIRMED.value,
        created_at=datetime.now(UTC).isoformat(),
    )
    save_record(state_dir, record)
    return record


def set_attempt_status(
    state_dir: Path,
    attempt_id: str,
    status: AttemptStatus,
) -> AttemptRecord:
    """Move a recorded attempt to a new status, returning the updated record."""
    existing = read_record(state_dir, AttemptRecord, attempt_id)
    if existing is None:
        raise UnknownAttemptError(attempt_id)
    updated = replace(existing, status=status.value)
    save_record(state_dir, updated)
    return updated
