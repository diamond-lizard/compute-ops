#!/usr/bin/env python3
# Read the durable recovery actions of the current installation, and the facts.
"""Only recorded actions are resolutions; nothing is inferred from resources."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.retention_view import Retained, retained
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3


@dataclass(frozen=True, slots=True)
class Resolved:
    """One audited recovery action exactly as its transaction recorded it."""

    revision: int
    action: Action
    provider: str
    kind: ResourceKind
    native_id: str | None
    attempt_id: str | None
    op_id: str | None
    at: int


@dataclass(frozen=True, slots=True)
class RecoveryFacts:
    """Retained resources and applicable resolutions from one snapshot."""

    retained: tuple[Retained, ...] = ()
    resolutions: tuple[Resolved, ...] = ()


def resolutions(db: sqlite3.Connection) -> tuple[Resolved, ...]:
    """Read the current installation's audited actions, oldest first."""
    rows = db.execute(
        "SELECT a.revision, a.action, a.provider, a.kind, a.native_id, "
        "a.attempt_id, a.op_id, a.at FROM restoration_action a "
        "JOIN installation USING (installation_id) ORDER BY a.revision"
    ).fetchall()
    return tuple(
        Resolved(row[0], Action(row[1]), row[2], ResourceKind(row[3]), *row[4:])
        for row in rows
    )


def recovery_facts(db: sqlite3.Connection) -> RecoveryFacts:
    """Capture retention and resolutions inside the caller's read transaction."""
    return RecoveryFacts(retained(db), resolutions(db))
