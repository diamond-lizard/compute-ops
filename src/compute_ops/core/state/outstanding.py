#!/usr/bin/env python3
# Enumerate outstanding deletion targets before a new rental is admitted.
"""Deletes, failed rentals (also before any intent) and volumes kept for good."""

from enum import Enum, auto
from typing import TYPE_CHECKING

from compute_ops.core.state.awaited_absence import awaits_absence
from compute_ops.core.state.cleanup_state import Cleanup, cleanup_state
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.volume_kept import volumes_kept_for_good
from compute_ops.core.state.volume_owner import made_for, unrecorded_acknowledged
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

type Target = tuple[ResourceId, ResourceKind]


class Obligation(Enum):
    """What remains to be done if the provider confirms the target is live."""

    DISCLOSE = auto()
    RESUME = auto()
    # A volume disclosed only if the listing still shows its instance's label.
    LABELLED = auto()


def _include_rental(work: Cleanup, targets: dict[Target, Obligation]) -> None:
    """Include fresh storage waiting on an instance even before its own instruction."""
    first = work.first
    if work.policy != "required" or first is None or work.uncertain:
        message = "Recover the outstanding rental before spending again"
        raise StateError(message)
    if work.instance and work.instance.identity and not work.instance.gone:
        instance = (work.instance.identity, ResourceKind.INSTANCE)
        if work.instance.exhausted:
            targets.setdefault(instance, Obligation.DISCLOSE)
        else:
            targets[instance] = Obligation.RESUME
    if work.volume and work.volume.identity and not work.volume.gone:
        volume = (work.volume.identity, ResourceKind.VOLUME)
        if first is ResourceKind.INSTANCE:
            # An earlier volume instruction may be suspended by a late instance.
            targets[volume] = Obligation.DISCLOSE
        elif work.volume_policy == "required":
            targets[volume] = Obligation.RESUME


def _held(db: sqlite3.Connection, key: Target) -> Obligation | None:
    """Say how a volume waits for an instance whose delete was acknowledged.

    While that instance is listed its volume cannot be deleted, so only the
    usual acknowledgement is asked for. An instance found by its label alone
    has an ID which is not on record.
    """
    found = made_for(db, key[0]) if key[1] is ResourceKind.VOLUME else None
    if found is None:
        return None
    if found.instance is not None:
        listed = TargetCheck(found.instance, ResourceKind.INSTANCE, Presence.LIVE)
        if awaits_absence(db, listed):
            return Obligation.DISCLOSE
    labelled = unrecorded_acknowledged(db, key[0].provider)
    return Obligation.LABELLED if labelled else None


def outstanding(db: sqlite3.Connection) -> dict[Target, Obligation]:
    """Group by exact target, never allowing an old refusal to mask pending work."""
    deletes = db.execute(
        "SELECT provider, native_id, kind, outcome, retired_at FROM deletion "
        "WHERE resolved_at IS NULL AND outcome IN ('pending', 'exhausted')",
    )
    targets: dict[Target, Obligation] = {}
    for provider, native, kind, outcome, retired in deletes:
        key = (ResourceId(provider, native), ResourceKind(kind))
        if outcome == "pending" and retired is None:
            targets[key] = Obligation.RESUME
        else:
            targets.setdefault(key, Obligation.DISCLOSE)
    rentals = db.execute(
        "SELECT o.op_id, o.disposition FROM operation o JOIN rental r USING (op_id) "
        "WHERE o.disposition IN ('open', 'unresolved', 'failed') AND "
        "(o.disposition <> 'failed' OR r.cleanup_policy = 'required')",
    )
    for op_id, disposition in rentals:
        if disposition == "open":
            message = "Recover the outstanding rental before spending again"
            raise StateError(message)
        _include_rental(cleanup_state(db, op_id), targets)
    for volume in volumes_kept_for_good(db):
        targets.setdefault((volume, ResourceKind.VOLUME), Obligation.DISCLOSE)
    for key, duty in targets.items():
        if duty is Obligation.RESUME:
            targets[key] = _held(db, key) or duty
    return targets
