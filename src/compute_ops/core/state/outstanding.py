#!/usr/bin/env python3
# Enumerate outstanding deletion targets before a new rental is admitted.
"""Exposure covers explicit deletes and failed rentals, including pre-intent work."""

from enum import Enum, auto
from typing import TYPE_CHECKING

from compute_ops.core.state.cleanup_state import Cleanup, cleanup_state
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

type Target = tuple[ResourceId, ResourceKind]


class Obligation(Enum):
    """What remains to be done if the provider confirms the target is live."""

    DISCLOSE = auto()
    RESUME = auto()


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
    return targets
