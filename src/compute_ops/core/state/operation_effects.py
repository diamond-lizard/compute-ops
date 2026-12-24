#!/usr/bin/env python3
# Determine which executions a deletion result may reopen before writing it.
"""Only a linked current rental can inherit a new cleanup obligation."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.delete_resolution import observe_absence
from compute_ops.core.state.delete_results import reconcile_delete, record_reply
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.deletions import deletion
from compute_ops.core.state.operation_origin import origin
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.unseen_settlement import verdict

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.delete_evidence import Debit, DeleteReport
    from compute_ops.core.state.operation_ids import Coverage
    from compute_ops.core.state.operation_write import Decision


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


def affected(db: sqlite3.Connection, effect: Effect) -> Affected:
    """Resolve the actual target from the debit, not from a caller-supplied ID."""
    if isinstance(effect, Absence):
        action = Action.FORGET if effect.forget_confirmed else Action.OUTCOME
        return Affected(effect.target, None, origin(db, effect.target), action)
    if isinstance(effect, Receipt):
        intent = deletion(db, effect.debit.delete_id)
        gone = verdict(db, intent, effect.report) == "confirmed"
        presence = Presence.ABSENT if gone else Presence.UNKNOWN
        target = TargetCheck(intent.identity, intent.kind, presence)
    else:
        intent = deletion(db, effect.delete_id)
        target = effect.target
        intent.check_target(target)
    return Affected(target, intent.op_id, origin(db, target), Action.OUTCOME)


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
