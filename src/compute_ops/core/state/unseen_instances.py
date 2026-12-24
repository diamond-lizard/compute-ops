#!/usr/bin/env python3
# Find created instances which no provider read has shown yet.
"""An unseen instance may exist and bill although nothing has reported it."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.term_reads import attached_volume
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3
    from decimal import Decimal

# Every created instance still recorded as present, seen or not.
PRESENT: Final = (
    "SELECT attempt_id FROM attempt WHERE kind = 'instance' "
    "AND status = 'confirmed' AND gone_at IS NULL "
    "ORDER BY created_at, attempt_id"
)
# Shared with callers that stream the rows and must keep a prefix on failure.
UNSEEN: Final = (
    "SELECT attempt_id FROM attempt AS a WHERE kind = 'instance' "
    "AND status = 'confirmed' AND gone_at IS NULL "
    "AND NOT EXISTS (SELECT 1 FROM instance_sighting AS s "
    "WHERE s.attempt_id = a.attempt_id) "
    "ORDER BY created_at, attempt_id"
)


@dataclass(frozen=True, slots=True)
class UnseenInstance:
    """What a message must name about one instance that may be billing."""

    attempt_id: str
    instance: ResourceId
    label: str
    hourly_rate: Decimal
    currency: str
    fresh_volume: ResourceId | None


def _fresh_volume(db: sqlite3.Connection, attempt_id: str) -> ResourceId | None:
    row = db.execute(
        "SELECT 1 FROM instance_terms WHERE attempt_id = ? "
        "AND fresh_attempt_id IS NOT NULL",
        (attempt_id,),
    ).fetchone()
    return None if row is None else attached_volume(db, attempt_id)


def _unseen(db: sqlite3.Connection, attempt_id: str) -> UnseenInstance:
    attempt = read_attempt(db, attempt_id)
    terms, native = attempt.quote.terms, attempt.result_id
    if not isinstance(terms, InstanceTerms) or native is None:
        message = "Instance attempt lacks its accepted terms or ID; restore state"
        raise StateError(message)
    return UnseenInstance(
        attempt_id,
        ResourceId(attempt.provider, native),
        attempt.label,
        terms.hourly_rate,
        attempt.quote.currency,
        _fresh_volume(db, attempt_id),
    )


def unseen_instances(db: sqlite3.Connection) -> tuple[UnseenInstance, ...]:
    """Read every pending unseen instance, oldest first."""
    return tuple(_unseen(db, row[0]) for row in db.execute(UNSEEN))
