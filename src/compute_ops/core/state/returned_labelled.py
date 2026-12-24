#!/usr/bin/env python3
# Imported by returned instance detection: a gone record found by its label.
"""Records are operational state, so this reads them; no index covers labels."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.resources import recorded
from compute_ops.core.state.returned_history import Past, record_gone
from compute_ops.core.state.returned_value import build
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.returned_value import Returned

_LABELLED: Final = (
    "SELECT native_id FROM resource "
    "WHERE provider = ? AND kind = 'instance' AND label = ?"
)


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
