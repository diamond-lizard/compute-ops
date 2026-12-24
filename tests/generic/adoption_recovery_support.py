#!/usr/bin/env python3
# Restore real sites, read back local facts and cut off writes mid-transaction.
"""Facts are plain reads of the installation; nothing is inserted by SQL."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import unresolved
from destroy_recovery_support import restore
from destroy_support import site
from sighting_support import seen_instance
from state_fixtures import viewed
from state_support import ACCOUNT

from compute_ops.core.state.connections import connection
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.recovery_progress import Action, Resolution, repair
from compute_ops.core.state.resources import Observation
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.resources import Resource, Target
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.identity import ResourceKind

type Act = Callable[[sqlite3.Connection, Stamp, Observation], object]
_QUERIES = (
    "SELECT kind, native_id, label, provenance, attempt_id FROM resource ORDER BY 1,2",
    "SELECT attempt_id, status, result_id FROM attempt ORDER BY 1",
    "SELECT attempt_id, ssh_at, pin_confirmed_at, completed_at FROM readiness",
    "SELECT op_id, cleanup_policy, volume_cleanup, retained_at FROM rental",
    "SELECT slot, state FROM pin_slot ORDER BY 1",
    "SELECT count(*) FROM deletion",
)
STOP = (
    "CREATE TEMP TRIGGER stop BEFORE INSERT ON restoration_action "
    "WHEN EXISTS (SELECT 1 FROM resource) "
    "BEGIN SELECT RAISE(ABORT, 'after recording'); END"
)


def restored_unresolved(parent: Path, kind: ResourceKind) -> tuple[Site, Attempt]:
    """Leave an unclear attempt, then restore a copy so recovery is pending."""
    place = site(parent)
    attempt = unresolved(place, kind)
    restore(place)
    return place, attempt


def restored_incomplete(parent: Path) -> tuple[Site, Resource]:
    """Record a seen instance with no readiness, then restore a copy."""
    place = site(parent)
    found = seen_instance(place)
    restore(place)
    return place, found


def facts(place: Site) -> tuple[list[tuple[object, ...]], ...]:
    """Read records, attempts, readiness, rentals, pin slots and deletions."""
    with viewed(place.bound.root) as db:
        return tuple(db.execute(sql).fetchall() for sql in _QUERIES)


def manual(db: sqlite3.Connection, expected: Stamp, live: Observation) -> object:
    """Adopt as a recovery repair, so the audit row is the last thing written."""
    target = live.target
    audit = Resolution(
        action=Action.ADOPT,
        kind=target.kind,
        native_id=target.identity.native_id,
        at=live.at,
    )
    with repair(db, expected, ACCOUNT, audit):
        return adopt_manual(db, ACCOUNT, live, "compute_ops")


def cut_off(place: Site, target: Target, act: Act) -> None:
    """Run ``act`` on one connection whose audit insert fails, expecting rollback."""
    root = place.bound.root
    expected = local_evidence(root).observed
    with (
        writer(root) as owner,
        installation(owner.root, owner) as tree,
        connection(tree.path, tree) as db,
    ):
        live = Observation(target, 5, inspect_pins(root / "active"))
        db.execute(STOP)
        with pytest.raises(sqlite3.IntegrityError, match="after recording"):
            act(db, expected, live)
