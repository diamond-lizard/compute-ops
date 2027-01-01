#!/usr/bin/env python3
# Find created instances which no provider read has shown yet.
"""An unseen instance may exist and bill although nothing has reported it."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.damaged_price import hourly_text
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.slot_agreement import records_disagree
from compute_ops.core.state.term_reads import attached_volume
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.core.state.unseen_queries import (
    FRESH_VOLUME,
    NEVER_SHOWN,
    ONE_UNSEEN,
    UNSEEN,
)
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from decimal import Decimal


@dataclass(frozen=True, slots=True)
class UnseenInstance:
    """What a message must name about one instance that may be billing."""

    attempt_id: str
    instance: ResourceId
    label: str
    hourly_rate: Decimal | None
    currency: str
    fresh_volume: ResourceId | None
    volume: ResourceId | None
    misfit: bool  # records which name it disagree

    def __str__(self) -> str:
        """Name the instance, its label and what it was accepted to cost."""
        ref = self.instance
        return (
            f"instance {ref.provider}:{ref.native_id} (label {self.label}, "
            f"accepted {hourly_text(self.hourly_rate, self.currency)})"
        )


def _unseen(db: sqlite3.Connection, attempt_id: str) -> UnseenInstance:
    attempt = read_attempt(db, attempt_id)
    terms, native = attempt.quote.terms, attempt.result_id
    if not isinstance(terms, InstanceTerms) or native is None:
        message = "Instance attempt lacks its accepted terms or ID; restore state"
        raise StateError(message)
    volume, ref = attached_volume(db, attempt_id), ResourceId(attempt.provider, native)
    return UnseenInstance(
        attempt_id,
        ref,
        attempt.label,
        terms.hourly_rate,
        attempt.quote.currency,
        volume if db.execute(FRESH_VOLUME, (attempt_id,)).fetchone() else None,
        volume,
        records_disagree(db, ref),
    )


def unseen_instances(db: sqlite3.Connection) -> tuple[UnseenInstance, ...]:
    """Read every pending unseen instance, oldest first."""
    return tuple(_unseen(db, row[0]) for row in db.execute(UNSEEN))


def unseen_instance(
    db: sqlite3.Connection, identity: ResourceId, kind: ResourceKind
) -> UnseenInstance | None:
    """Return the pending unseen instance with this exact identity, if it is one."""
    if kind is not ResourceKind.INSTANCE:
        return None
    row = db.execute(ONE_UNSEEN, (identity.provider, identity.native_id)).fetchone()
    return None if row is None else _unseen(db, row[0])


def never_shown_on(
    db: sqlite3.Connection, volume: ResourceId
) -> tuple[UnseenInstance, ...]:
    """Read the never-shown instances of a volume, forgotten ones included."""
    rows = db.execute(NEVER_SHOWN, (volume.provider,)).fetchall()
    found = (_unseen(db, row[0]) for row in rows)
    return tuple(item for item in found if item.volume == volume)


def concerning(
    db: sqlite3.Connection, identity: ResourceId, kind: ResourceKind
) -> tuple[UnseenInstance, ...]:
    """Read the pending unseen instance itself, or a volume's never-shown ones."""
    if kind is ResourceKind.VOLUME:
        return never_shown_on(db, identity)
    found = unseen_instance(db, identity, kind)
    return () if found is None else (found,)
