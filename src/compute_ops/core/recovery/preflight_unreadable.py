#!/usr/bin/env python3
# Keep a known unresolved attempt as a typed blocker when its terms fail.
"""The plain attempt row is read on its own, so a bad terms row loses little."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.preflight_gaps import READ_ERRORS
from compute_ops.core.recovery.preflight_unreadable_types import UnreadableCreate
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.identity import ResourceKind, nonempty_text

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.recovery.preflight_gap_types import GapReason
    from compute_ops.core.recovery.preflight_step_types import StepKind

_PLAIN: Final = (
    "SELECT provider, kind, label, status, result_id FROM attempt WHERE attempt_id = ?"
)


def unreadable(
    db: sqlite3.Connection,
    attempt_id: str,
    reason: GapReason,
    *,
    usable: bool,
    unpriced: StepKind | None = None,
) -> UnreadableCreate:
    """Keep what the plain attempt row still shows, or only the ID and reason.

    usable says that only the volume link failed; it is dropped with the row.
    """
    try:
        row = db.execute(_PLAIN, (attempt_id,)).fetchone()
        return UnreadableCreate(
            attempt_id=attempt_id,
            provider=nonempty_text(row[0], "provider"),
            kind=ResourceKind(row[1]),
            label=nonempty_text(row[2], "label"),
            status=AttemptStatus(row[3]),
            reason=reason,
            usable=usable,
            result_id=row[4] if isinstance(row[4], str) and row[4] else None,
            unpriced=unpriced,
        )
    except READ_ERRORS:
        return UnreadableCreate(
            attempt_id=attempt_id,
            provider=None,
            kind=None,
            label=None,
            status=None,
            reason=reason,
            usable=False,
        )
