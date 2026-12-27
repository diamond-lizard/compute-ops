#!/usr/bin/env python3
# Imported by forgetting: choose whose records an ID names, and what would go.
"""Nothing here decides which of two contradicting records is right."""

from typing import TYPE_CHECKING

from compute_ops.core.state.instance_choice import chosen_target
from compute_ops.core.state.instance_found import Records
from compute_ops.core.state.instance_records import Key, loose_keys, rows_naming

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.instance_records import Row
    from compute_ops.providers.base.identity import ResourceId


def _others(
    db: sqlite3.Connection, provider: str, target: Row | None
) -> tuple[Row, ...]:
    """Read the other records which share an ID with the target."""
    ids = [] if target is None else sorted(target.ids)
    found = {
        (row.provider, row.native_id): row
        for native in ids
        for row in rows_naming(db, provider, native)
        if row != target
    }
    return tuple(found[key] for key in sorted(found))


def _held(provider: str, target: Row | None, claimed: frozenset[str]) -> list[Key]:
    """Return the target's own host-key entry, unless another record needs it.

    A retired one has nothing left to remove.
    """
    if target is None or target.key_provider != provider or target.key_id is None:
        return []
    if target.key_id in claimed or target.key_state in (None, "retired"):
        return []
    return [Key(target.slot, target.key_id, target.key_state)]


def records_of(
    db: sqlite3.Connection,
    instance: ResourceId,
    target: Row | None,
    *,
    interrupted: bool = False,
) -> Records:
    """Read what goes with ``target``, the record taken for this ID, if any.

    With ``interrupted``, every host-key removal left unfinished is included,
    whatever ID it names, since the records which led to it may be gone.
    """
    provider, named = instance.provider, instance.native_id
    others = _others(db, provider, target)
    claimed = frozenset[str]().union(*(row.claims for row in others))
    own = {named} if target is None else (target.ids | {named}) - claimed
    loose = [
        key
        for key in loose_keys(db, provider)
        if key.instance_id in own or (interrupted and key.state == "removing")
    ]
    # The target's own come first, so a stuck leftover of another cannot block it.
    loose.sort(key=lambda key: key.instance_id not in own)
    keys = (*_held(provider, target, claimed), *loose)
    return Records(provider, named, target, others, keys)


def select_records(
    db: sqlite3.Connection, instance: ResourceId, *, interrupted: bool = False
) -> Records:
    """Read what this ID leads to; ``interrupted`` is as for ``records_of``."""
    target = chosen_target(db, instance.provider, instance.native_id)
    return records_of(db, instance, target, interrupted=interrupted)
