#!/usr/bin/env python3
# Read the durable recovery actions of the current installation, and the facts.
"""Only recorded actions are resolutions; nothing is inferred from resources."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.contradictory_records import (
    Contradiction,
    contradictory_records,
)
from compute_ops.core.state.recovery_checks import gone_records
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.retention_view import Retained, retained
from compute_ops.core.state.retired_volumes import retired_fresh_volumes
from compute_ops.core.state.slot_agreement import misfit_instances
from compute_ops.core.state.unseen_instances import UnseenInstance, unseen_instances
from compute_ops.providers.base.identity import ResourceId, ResourceKind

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
    """Retention, resolutions and unsettled resource facts from one snapshot.

    ``gone`` names records observed gone; ``pending_pins`` names instances whose
    pin file change was started and never settled; ``unseen_instances`` holds
    created instances which no provider read has shown yet, ``misfits`` the
    instances named by saved records which disagree, and ``contradictions``
    each connected set of contradicting records.
    """

    retained: tuple[Retained, ...] = ()
    resolutions: tuple[Resolved, ...] = ()
    retired_volumes: frozenset[ResourceId] = frozenset()
    gone: frozenset[tuple[ResourceId, ResourceKind]] = frozenset()
    pending_pins: tuple[ResourceId, ...] = ()
    unseen_instances: tuple[UnseenInstance, ...] = ()
    misfits: frozenset[ResourceId] = frozenset()
    contradictions: tuple[Contradiction, ...] = ()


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


def pending_pins(db: sqlite3.Connection) -> tuple[ResourceId, ...]:
    """Name every outstanding pin intent, not only those of requested slots."""
    rows = db.execute(
        "SELECT provider, instance_id FROM pin_write "
        "JOIN pin_slot USING (slot) ORDER BY slot"
    ).fetchall()
    return tuple(ResourceId(provider, native) for provider, native in rows)


def recovery_facts(db: sqlite3.Connection) -> RecoveryFacts:
    """Capture the recovery facts inside the caller's read transaction."""
    return RecoveryFacts(
        retained(db),
        resolutions(db),
        retired_fresh_volumes(db),
        gone_records(db),
        pending_pins(db),
        unseen_instances(db),
        misfit_instances(db),
        contradictory_records(db),
    )
