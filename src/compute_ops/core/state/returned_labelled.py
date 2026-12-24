#!/usr/bin/env python3
# Imported by returned instance detection: releases, and gone records by label.
"""Releases are permanent rows; records are operational, with no label index."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.candidates import released_candidates
from compute_ops.core.state.release_evidence import released_label
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.returned_history import Past, destroyed_here, record_gone
from compute_ops.core.state.returned_value import build
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.returned_value import Returned

_LABELLED: Final = (
    "SELECT native_id FROM resource "
    "WHERE provider = ? AND kind = 'instance' AND label = ?"
)


def released_here(
    db: sqlite3.Connection, ref: ResourceId, label: str | None, *, once: bool
) -> Returned | None:
    """Judge an instance by the release with its label, or with its ID as candidate.

    ``once`` says this ID was recorded here. That history, or a later destruction
    of the ID, says more than its having been an unproven candidate.
    """
    provider, kind, listed = ref.provider, ResourceKind.INSTANCE, (ref, label)
    if label and (release := released_label(db, provider, kind, label)):
        freed = (Past.RELEASED, release.released_at)
        return build(db, listed, freed, None, (release.attempt_id, label))
    found = released_candidates(db, provider, kind.value, ref.native_id)
    if once or (held := next(found, None)) is None:
        return None
    if (ended := destroyed_here(db, provider, ref.native_id)) is not None:
        return build(db, listed, ended, ref.native_id, (None, None))
    freed, own = (Past.RELEASED, held.released_at), (held.attempt_id, None)
    return replace(build(db, listed, freed, ref.native_id, own), candidate=True)


def gone_labelled(
    db: sqlite3.Connection, ref: ResourceId, label: str
) -> Returned | None:
    """Judge an instance by the gone record, manual too, which has its label."""
    for (native,) in db.execute(_LABELLED, (ref.provider, label)).fetchall():
        record = recorded(db, ResourceId(ref.provider, native), ResourceKind.INSTANCE)
        if record is not None and (at := record_gone(db, record)) is not None:
            known, past = (record.attempt_id, label), (Past.GONE, at)
            return build(db, (ref, label), past, native, known)
    return None
