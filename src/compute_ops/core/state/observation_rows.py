#!/usr/bin/env python3
# Materialise current operation evidence inside a short read transaction.
"""Never infer execution from durable rows or inspect unbounded history."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.deletions import deletion
from compute_ops.core.state.operation_observations import Work
from compute_ops.core.state.operation_outcome import Outcome
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3


def _work(db: sqlite3.Connection, outcome: Outcome, volume: str | None) -> Work:
    key = (outcome.op_id,)
    creates = db.execute(
        "SELECT attempt_id FROM attempt WHERE op_id = ? "
        "ORDER BY created_at, attempt_id",
        key,
    )
    deletes = db.execute(
        "SELECT delete_id FROM deletion WHERE op_id = ? ORDER BY kind", key
    )
    startup = db.execute(
        "SELECT attempt_id FROM readiness JOIN attempt USING (attempt_id) "
        "WHERE op_id = ? AND status = 'confirmed'",
        key,
    ).fetchone()
    uncertain = db.execute(
        "SELECT d.delete_id FROM deletion d WHERE op_id = ? AND EXISTS ("
        "SELECT 1 FROM delete_try t WHERE t.delete_id = d.delete_id "
        "AND t.outcome = 'uncertain' AND t.effect_resolved_at IS NULL) ORDER BY kind",
        key,
    )
    return Work(
        outcome,
        tuple(read_attempt(db, row[0]) for row in creates),
        tuple(deletion(db, row[0]) for row in deletes),
        readiness(db, startup[0]) if startup else None,
        volume,
        tuple(row[0] for row in uncertain),
    )


def current(db: sqlite3.Connection) -> tuple[Work, ...]:
    """Read only operational rows, in deterministic order across snapshots."""
    rows = db.execute(
        "SELECT o.op_id, o.provider, o.origin_installation, o.purpose, o.stage, "
        "o.disposition, o.ended_at, r.existing_volume_id, h.op_id FROM operation o "
        "LEFT JOIN rental r USING (op_id) LEFT JOIN history_operation h "
        "ON h.op_id = o.op_id ORDER BY o.op_id",
    )
    work = []
    for *fields, volume, duplicate in rows:
        if duplicate is not None:
            message = "Conflicting current and historical operation; inspect state"
            raise StateError(message)
        work.append(_work(db, Outcome(*fields), volume))
    return tuple(work)


def transferred(db: sqlite3.Connection, previous: Outcome) -> Outcome:
    """Accept a vanished operation only with a matching terminal history record."""
    row = db.execute(
        "SELECT op_id, provider, origin_installation, purpose, stage, disposition, "
        "ended_at FROM history_operation WHERE op_id = ? AND provider = ? "
        "AND origin_installation = ? AND purpose = ?",
        (previous.op_id, previous.provider, previous.origin, previous.purpose),
    ).fetchone()
    result = Outcome(*row) if row is not None else None
    if result is None or not result.terminal:
        message = "Operation disappeared without proven completion; inspect local state"
        raise StateError(message)
    return result


def transfers(
    db: sqlite3.Connection, earlier: tuple[Work, ...], work: tuple[Work, ...]
) -> tuple[Outcome, ...]:
    """Follow a disappearing identity by primary key only, never by label."""
    remaining = {item.outcome.op_id: item.outcome for item in work}
    moved = []
    for item in earlier:
        old = item.outcome
        latest = remaining.get(old.op_id)
        if latest is None:
            moved.append(transferred(db, old))
        elif (
            old.provider != latest.provider
            or old.origin != latest.origin
            or old.purpose != latest.purpose
        ):
            message = "Operation identity changed; inspect local state"
            raise StateError(message)
    return tuple(moved)
