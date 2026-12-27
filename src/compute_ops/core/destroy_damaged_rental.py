#!/usr/bin/env python3
# Imported by the checks of a failed destruction: the rental which made the target.
"""Read only; a rental the destruction never needs is not named."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.destroy_damaged_operation import (
    operation,
    read_row,
    read_rows,
)

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.state.deletions import Deletion

_ATTEMPT: Final = (
    "SELECT a.op_id, a.provider FROM resource s JOIN attempt a USING (attempt_id) "
    "WHERE s.provider = ? AND s.kind = ? AND s.native_id = ? AND a.gone_at IS NULL"
)
# The rental's own delete of this kind, still unconfirmed, whatever its tries.
_OWN: Final = (
    "SELECT 1 FROM deletion WHERE op_id = ? AND kind = ? "
    "AND resolved_at IS NULL AND retired_at IS NULL"
)
_RENTAL: Final = (
    "SELECT cleanup_policy, volume_cleanup, attachment, existing_volume_id, "
    "mount_path, required_level FROM rental WHERE op_id = ?"
)
_POLICY: Final = "SELECT cleanup_policy FROM rental WHERE op_id = ?"
# Every creation of the rental, with what continuing it reads of each.
_ATTEMPTS: Final = (
    "SELECT attempt_id, kind, status, label, result_id, candidate_id, gone_at "
    "FROM attempt WHERE op_id = ?"
)
_ATTACHED: Final = (
    "SELECT attached_volume_id, fresh_attempt_id FROM instance_terms "
    "WHERE attempt_id = ?"
)
_READINESS: Final = "SELECT * FROM readiness WHERE attempt_id = ?"
_UNFINISHED: Final = ("eligible", "required")


def damaged_rental(
    db: sqlite3.Connection, target: Target, intent: Deletion | None
) -> str | None:
    """Check the rental which created the target, where destroying it needs one.

    That is where the delete is the rental's own cleanup, or where the rental is
    unfinished, so that recording the removal continues it.
    """
    key = (target.identity.provider, target.kind.value, target.identity.native_id)
    made = db.execute(_ATTEMPT, key).fetchone()
    if made is None:
        return None
    op_id, provider = made
    name = f"the rental of {target.kind.value} {target.qualified}"
    rental = read_row(db, _RENTAL, op_id)
    own = db.execute(_OWN, (op_id, target.kind.value)).fetchone() is not None
    if isinstance(rental, str):
        policy = read_row(db, _POLICY, op_id)
        if isinstance(policy, str):  # A missing row stops only its own delete.
            unfinished = policy != "is missing"
        else:
            unfinished = policy[0] in _UNFINISHED
        return f"The saved record of {name} {rental}" if own or unfinished else None
    pending = intent is not None and intent.op_id == op_id
    if pending and rental[0] != "required":
        return f"The saved record of {name} does not fit its pending delete"
    if rental[0] not in _UNFINISHED:
        return None
    return _continued(db, op_id, provider, name)


def _continued(
    db: sqlite3.Connection, op_id: str, provider: str, name: str
) -> str | None:
    """Check what continuing an unfinished rental reads besides its own row."""
    found = operation(db, op_id, provider, f"the operation of {name}")
    if isinstance(found, str):
        return found
    attempts = read_rows(db, _ATTEMPTS, op_id)
    if isinstance(attempts, str):
        return f"The saved record of the creation attempts of {name} {attempts}"
    for attempt_id, kind, status, *_ in attempts:
        if (kind, status) == ("instance", "confirmed"):
            return _instance(db, attempt_id, name)
    return None


def _instance(db: sqlite3.Connection, attempt_id: str, name: str) -> str | None:
    """Check the terms and readiness of the rental's confirmed instance."""
    for query, what in ((_ATTACHED, "accepted terms"), (_READINESS, "readiness")):
        row = read_row(db, query, attempt_id)
        if isinstance(row, str):
            return f"The saved record of the {what} of {name} {row}"
    return None
