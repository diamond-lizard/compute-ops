#!/usr/bin/env python3
# Imported by returned instance detection: what state knows of one listed instance.
"""A record, a release by label or candidate ID, a pin slot or an attempt's label."""

from typing import TYPE_CHECKING

from compute_ops.core.state.resources import recorded
from compute_ops.core.state.returned_attempts import labelled, resulted
from compute_ops.core.state.returned_history import (
    Past,
    destroyed_here,
    ending,
    record_gone,
)
from compute_ops.core.state.returned_labelled import gone_labelled, released_here
from compute_ops.core.state.returned_value import build
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.returned_attempts import Made
    from compute_ops.core.state.returned_value import Returned

_INSTANCE = ResourceKind.INSTANCE
_SLOT = "SELECT 1 FROM pin_slot WHERE provider = ? AND instance_id = ?"


def _own_record(
    db: sqlite3.Connection, provider: str, made: Made | None
) -> Resource | None:
    """Return the current record of the attempt's own instance, if it has one."""
    if made is None:
        return None
    record = recorded(db, ResourceId(provider, made.native_id), _INSTANCE)
    if record is None or record.attempt_id != made.attempt_id:
        return None
    return record


def of_record(
    db: sqlite3.Connection, record: Resource, label: str | None
) -> Returned | None:
    """Judge a listed instance with a record: returned only once recorded gone."""
    at = record_gone(db, record)
    if at is None:
        return None
    ref, past = record.target.identity, (Past.GONE, at)
    known = (record.attempt_id, record.target.label)
    return build(db, (ref, label), past, ref.native_id, known)


def _made(
    db: sqlite3.Connection, ref: ResourceId, label: str | None, *, once: bool
) -> Made | None:
    """Find the past attempt about this ID, or else the one with this label."""
    if once and (own := resulted(db, ref.provider, ref.native_id)) is not None:
        return own
    made = labelled(db, ref.provider, label) if label else None
    if made is None or (once and made.native_id != ref.native_id):
        return None
    return made


def of_unrecorded(
    db: sqlite3.Connection, ref: ResourceId, label: str | None
) -> Returned | None:
    """Judge a listed instance without a record by releases, then by ID or label."""
    provider, listed = ref.provider, (ref, label)
    once = db.execute(_SLOT, (provider, ref.native_id)).fetchone() is not None
    if (freed := released_here(db, ref, label, once=once)) is not None:
        return freed
    made = _made(db, ref, label, once=once)
    if made is None and not once:
        if label and (gone := gone_labelled(db, ref, label)) is not None:
            return gone
        # A destruction of an instance never recorded here is found by its ID only
        # until archived: history has no index for that and is never scanned.
        if (ended := destroyed_here(db, provider, ref.native_id)) is None:
            return None
        return build(db, listed, ended, ref.native_id, (None, None))
    native = ref.native_id if once or made is None else made.native_id
    attempt_id = None if made is None else made.attempt_id
    past: tuple[Past, int | None]  # None: its own instance is recorded and present
    if (record := _own_record(db, provider, made)) is None:
        past = ending(db, provider, native, made)
    elif (at := record_gone(db, record)) is not None:
        past = (Past.GONE, at)
    else:
        return None
    return build(db, listed, past, native, (attempt_id, None))
