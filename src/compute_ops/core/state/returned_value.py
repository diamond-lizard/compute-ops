#!/usr/bin/env python3
# Imported by returned instance detection: the value naming one returned instance.
"""The accepted rate comes from the attempt's own terms, live or archived."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.damaged_price import DAMAGED_PRICE
from compute_ops.core.state.exposure import Rate
from compute_ops.core.state.term_reads import read_terms
from compute_ops.core.state.terms import InstanceTerms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.returned_history import Past
    from compute_ops.providers.base.identity import ResourceId

_CURRENCY = (
    "SELECT currency, label, 0 FROM attempt WHERE attempt_id = ? "
    "UNION ALL SELECT currency, label, 1 FROM history_attempt WHERE attempt_id = ?"
)


@dataclass(frozen=True, slots=True)
class Returned:
    """A listed instance and what state knows of it; None was not established.

    ``past_id`` is the instance the history is about, which differs from the
    listed one when only the label matches. ``expected`` is the tool label
    state gave that instance.
    """

    instance: ResourceId
    label: str | None
    past: Past
    at: int | None = None
    past_id: str | None = None
    attempt_id: str | None = None
    archived: bool = False
    accepted: Rate | str | None = None  # a str says why a saved rate is unknown
    expected: str | None = None
    candidate: bool = False  # the ID was only a released attempt's unproven one


def build(
    db: sqlite3.Connection,
    listed: tuple[ResourceId, str | None],
    past: tuple[Past, int | None],
    past_id: str | None,
    known: tuple[str | None, str | None],
) -> Returned:
    """Add where the attempt is kept, its label and what it was accepted to cost.

    ``known`` is the attempt ID and, without one, the recorded label.
    """
    archived = False
    rate: Rate | str | None = None
    attempt_id, expected = known
    if attempt_id is not None:
        key = (attempt_id, attempt_id)
        currency, expected, kept = db.execute(_CURRENCY, key).fetchone()
        terms = read_terms(db, attempt_id, ResourceKind.INSTANCE)
        if isinstance(terms, InstanceTerms):
            hourly = terms.hourly_rate
            rate = DAMAGED_PRICE if hourly is None else Rate(hourly, currency, "hour")
        archived = bool(kept)
    return Returned(*listed, *past, past_id, attempt_id, archived, rate, expected)
