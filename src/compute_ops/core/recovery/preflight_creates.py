#!/usr/bin/env python3
# Read each creation to protect and its linked volume, never dropping a blocker.
"""A known attempt whose terms fail stays a typed blocker beside its gap."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection
from compute_ops.core.recovery.preflight_gaps import READ_ERRORS
from compute_ops.core.recovery.preflight_links import read_link
from compute_ops.core.recovery.preflight_rows import account_for, rows_of
from compute_ops.core.recovery.preflight_types import CreateExposure
from compute_ops.core.recovery.preflight_unreadable import unreadable
from compute_ops.core.recovery.preflight_unreadable_types import UnreadableCreate
from compute_ops.core.state.attempt_operation import operation_of
from compute_ops.core.state.attempts import Attempt, read_attempt
from compute_ops.core.state.damaged_price import require_priced
from compute_ops.core.state.slot_agreement import records_disagree
from compute_ops.core.state.unresolved_attempts import UNRESOLVED
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.recovery.preflight_gaps import Gaps


def _releasable(db: sqlite3.Connection, attempt: Attempt) -> bool:
    """Whether the release command also finds the record of its operation."""
    try:
        operation_of(db, attempt)
    except READ_ERRORS:
        return False
    return True


def _create(
    db: sqlite3.Connection, accounts: dict[str, str], attempt_id: str, gaps: Gaps
) -> CreateExposure | UnreadableCreate:
    try:
        attempt = read_attempt(db, attempt_id)
        account = account_for(accounts, attempt.provider)
    except READ_ERRORS as error:
        reason = gaps.add(GapSection.ATTEMPT, error, attempt_id)
        return unreadable(db, attempt_id, reason, usable=False)
    try:
        volume = read_link(db, attempt)
        native = attempt.result_id
        misfit = native is not None and records_disagree(
            db, ResourceId(attempt.provider, native)
        )
    except READ_ERRORS as error:
        reason = gaps.add(GapSection.ATTEMPT, error, attempt_id)
        return unreadable(db, attempt_id, reason, usable=True)
    try:
        require_priced(attempt.quote, attempt_id)
    except READ_ERRORS as error:
        reason = gaps.add(GapSection.ATTEMPT, error, attempt_id)
        only = _releasable(db, attempt)
        return unreadable(db, attempt_id, reason, usable=False, price_only=only)
    return CreateExposure(
        account=account, attempt=attempt, volume=volume, misfit=misfit
    )


def read_creates(
    db: sqlite3.Connection, accounts: dict[str, str], gaps: Gaps, instances: str
) -> tuple[tuple[CreateExposure, ...], tuple[UnreadableCreate, ...]]:
    """Read every unresolved attempt and the confirmed ``instances`` query's.

    A failed fetch keeps the IDs already read.
    """
    ids = [
        row
        for query in (UNRESOLVED, instances)
        for row in rows_of(db, query, GapSection.ATTEMPTS, gaps)
    ]
    known: list[CreateExposure] = []
    unread: list[UnreadableCreate] = []
    for (attempt_id,) in ids:
        if not isinstance(attempt_id, str):
            gaps.note(GapSection.ATTEMPTS, GapReason.INVALID)
            continue
        found = _create(db, accounts, attempt_id, gaps)
        if isinstance(found, UnreadableCreate):
            unread.append(found)
        else:
            known.append(found)
    return tuple(known), tuple(unread)
