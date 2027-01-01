#!/usr/bin/env python3
# Imported by rent preparation and admission: refuse over a damaged saved price.
"""Name the command which clears it; other damage keeps the unreadable wording."""

from typing import TYPE_CHECKING

from compute_ops.core.release_line import release_command
from compute_ops.core.state.attempt_operation import operation_of
from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.core.state.damaged_price import unreadable_terms
from compute_ops.core.state.damaged_record import (
    DamagedRecordError,
    UnreadableRecordError,
)
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.rent_priced import damaged_attempt

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.attempts import Attempt


def _readable(db: sqlite3.Connection, attempt_id: str) -> Attempt:
    """Read what the clearing commands read; anything else damaged refuses."""
    attempt = read_attempt(db, attempt_id)
    operation_of(db, attempt)
    rental = "SELECT 1 FROM rental WHERE op_id = ?"
    if db.execute(rental, (attempt.op_id,)).fetchone() is None:
        raise unreadable_terms(attempt_id)
    return attempt


def _clearing(attempt: Attempt, command: str) -> str:
    """Say what is damaged and what clears it."""
    damaged, rented = "A saved price of", "is damaged, so nothing new is rented."
    if attempt.status is not AttemptStatus.CONFIRMED:
        release = release_command(attempt.attempt_id, attempt.quote.kind, command)
        return f"{damaged} rental attempt {attempt.attempt_id} {rented} {release}"
    name = f"{attempt.provider}:{attempt.result_id}"
    return (
        f"{damaged} instance {name} {rented} If you no longer need it, destroy it "
        f"with '{command} destroy-instance {name}'. Once Vast no longer lists it, "
        f"'{command} forget --instance {name}' drops its record"
    )


def require_rates(root: Path, command: str) -> None:
    """Refuse while a live or unsettled instance has a damaged saved price.

    Raises ``UnreadableRecordError``, about the oldest such attempt.
    """
    if (attempt_id := damaged_attempt(root)) is None:
        return
    try:
        with installation(root) as tree, snapshot(tree) as db:
            attempt = _readable(db, attempt_id)
    except (DamagedRecordError, ValueError, TypeError) as error:
        raise unreadable_terms(attempt_id) from error
    raise UnreadableRecordError(_clearing(attempt, command))
