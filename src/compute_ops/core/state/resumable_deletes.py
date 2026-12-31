#!/usr/bin/env python3
# Find the explicit deletions an ordinary interruption left unfinished.
"""Local work only: restored, retired, exhausted and cleanup rows never qualify."""

from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import account_id
from compute_ops.core.state.cleanup_gate import require_instance_gone
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.deletions import Deletion, deletion
from compute_ops.core.state.installation import installation
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount

ELIGIBLE = (
    "SELECT d.delete_id FROM deletion d "
    "JOIN installation i ON d.authorization_installation = i.installation_id "
    "JOIN operation o ON o.op_id = d.op_id AND o.provider = d.provider "
    "WHERE d.authority = 'explicit' AND d.outcome = 'pending' "
    "AND d.retired_at IS NULL AND d.resolved_at IS NULL "
    "AND o.origin_installation = i.installation_id "
    "AND o.disposition IN ('open', 'unresolved') AND o.ended_at IS NULL "
)
# Instances first, so a volume is never attempted ahead of its machine.
ORDERED = ELIGIBLE + "ORDER BY d.kind <> 'instance', d.authorized_at, d.delete_id"


def resumable_ids(db: sqlite3.Connection) -> tuple[str, ...]:
    """Return the IDs of unfinished explicit deletions, in the order to try them.

    Nothing qualifies while a restoration recovery is pending: restored
    instructions are retired, and anything newer needs fresh interactive consent.
    """
    if pending_recovery(db) is not None:
        return ()
    return tuple(row[0] for row in db.execute(ORDERED).fetchall())


def candidate(db: sqlite3.Connection, delete_id: str) -> Deletion | None:
    """Re-read one deletion, or None once an earlier target retired or settled it."""
    if pending_recovery(db) is not None:
        return None
    row = db.execute(ELIGIBLE + "AND d.delete_id = ?", (delete_id,)).fetchone()
    return None if row is None else deletion(db, delete_id)


def belongs(db: sqlite3.Connection, proof: VerifiedAccount, intent: Deletion) -> bool:
    """Return whether the proof is the bound account this deletion belongs to."""
    if proof.provider != intent.identity.provider:
        return False
    return account_id(db, proof.provider) == proof.account_id


def refusal(db: sqlite3.Connection, probe: TargetCheck) -> str | None:
    """Return the instance-first policy refusal for a volume, if there is one."""
    try:
        require_instance_gone(db, probe)
    except StateError as policy:
        return str(policy)
    return None


def ordering(root: Path, intent: Deletion) -> str | None:
    """Return why a live volume must wait for its rental's instance, else None.

    A short separate local read, taken only when a send may follow (the target
    was seen live, or is sent to although unlisted) and never while a provider
    call is in progress. Only this policy refusal is caught; storage failures are
    never swallowed.
    """
    if intent.kind is not ResourceKind.VOLUME:
        return None
    probe = TargetCheck(intent.identity, intent.kind, Presence.UNKNOWN)
    with installation(root) as tree, snapshot(tree) as db:
        return refusal(db, probe)
