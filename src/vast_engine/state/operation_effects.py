#!/usr/bin/env python3
# Determine which executions a deletion result may reopen before writing it.
"""Only a linked current rental can inherit a new cleanup obligation."""

import sqlite3
from dataclasses import dataclass

from vast_engine.state.delete_evidence import Debit, DeleteReport, classify
from vast_engine.state.delete_resolution import observe_absence
from vast_engine.state.delete_results import reconcile_delete, record_reply
from vast_engine.state.deletion_types import Presence, TargetCheck
from vast_engine.state.deletions import deletion
from vast_engine.state.operation_ids import Coverage
from vast_engine.state.operation_write import Decision
from vast_engine.state.recovery_progress import Action


@dataclass(frozen=True, slots=True)
class Receipt:
    """One specific committed debit and its provider response."""

    debit: Debit
    report: DeleteReport


@dataclass(frozen=True, slots=True)
class Recheck:
    """Reconcile one outstanding instruction against a fresh observation."""

    delete_id: str
    target: TargetCheck


@dataclass(frozen=True, slots=True)
class Absence:
    """Verified later absence, with separate authority for explicit forgetting."""

    target: TargetCheck
    forget_confirmed: bool = False


type Effect = Receipt | Recheck | Absence


@dataclass(frozen=True, slots=True)
class Affected:
    """A single exact target can have only one originating resource row."""

    target: TargetCheck
    primary: str | None
    linked: str | None
    action: Action


def _origin(db: sqlite3.Connection, target: TargetCheck) -> str | None:
    if target.presence is not Presence.ABSENT:
        return None
    row = db.execute(
        "SELECT a.op_id FROM resource s JOIN attempt a USING (attempt_id) "
        "JOIN rental r ON r.op_id = a.op_id JOIN operation o ON o.op_id = a.op_id "
        "JOIN installation ON origin_installation = installation_id "
        "WHERE s.provider = ? AND s.kind = ? AND s.native_id = ? "
        "AND a.gone_at IS NULL AND r.retained_at IS NULL "
        "AND r.cleanup_policy IN ('eligible','required')",
        target.key,
    ).fetchone()
    return str(row[0]) if row else None


def affected(db: sqlite3.Connection, effect: Effect) -> Affected:
    """Resolve the actual target from the debit, not from a caller-supplied ID."""
    if isinstance(effect, Absence):
        action = Action.FORGET if effect.forget_confirmed else Action.OUTCOME
        return Affected(effect.target, None, _origin(db, effect.target), action)
    if isinstance(effect, Receipt):
        intent = deletion(db, effect.debit.delete_id)
        gone = classify(intent, effect.report) == "confirmed"
        presence = Presence.ABSENT if gone else Presence.UNKNOWN
        target = TargetCheck(intent.identity, intent.kind, presence)
    else:
        intent = deletion(db, effect.delete_id)
        target = effect.target
        intent.check_target(target)
    return Affected(target, intent.op_id, _origin(db, target), Action.OUTCOME)


def apply(scope: Coverage, decision: Decision, effect: Effect) -> None:
    """Record the original, fully validated result in the guarded transaction."""
    proof, at = decision.proof, decision.at
    if isinstance(effect, Receipt):
        record_reply(scope, proof, effect.debit, effect.report, at)
    elif isinstance(effect, Recheck):
        reconcile_delete(scope, proof, effect.delete_id, effect.target, at)
    else:
        forget = effect.forget_confirmed
        observe_absence(scope, proof, effect.target, at, forget_confirmed=forget)
