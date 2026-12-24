#!/usr/bin/env python3
# Match one adoption target's label against attempts and other records.
"""A gone record may give way and a restored attempt be settled; else it refuses."""

import re
from typing import TYPE_CHECKING

from compute_ops.core.state import retention_match as rm
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.returned_history import record_gone
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.resources import Target


def require_complete_label(label: str, prefix: str) -> None:
    """Require exactly ``<prefix>_<32 hex digits>`` for a tool-created resource."""
    head, _, suffix = label.rpartition("_")
    if (
        head != prefix
        or not re.fullmatch(r"[A-Za-z0-9_]{1,31}", head)
        or not re.fullmatch(r"[0-9a-fA-F]{32}", suffix)
    ):
        message = "Manual adoption requires a complete tool label"
        raise StateError(message)


def replaced_records(db: sqlite3.Connection, target: Target) -> tuple[str, ...]:
    """Name the other instance IDs recorded as gone under this label.

    Their records give way to the target. Any other record of another ID with
    the label is a conflict.
    """
    provider, kind = target.identity.provider, target.kind
    rows = db.execute(
        "SELECT native_id FROM resource WHERE provider = ? AND kind = ? "
        "AND label = ? AND native_id <> ? ORDER BY native_id",
        (provider, kind.value, target.label, target.identity.native_id),
    ).fetchall()
    for (native,) in rows:
        record = recorded(db, ResourceId(provider, native), kind)
        instance = kind is ResourceKind.INSTANCE
        if not instance or record is None or record_gone(db, record) is None:
            raise StateError(rm.CONFLICT)
    return tuple(str(row[0]) for row in rows)


def restored_attempt(
    db: sqlite3.Connection, target: Target, *, recovering: bool
) -> str | None:
    """Return the restored unresolved attempt this target settles, if there is one.

    Refuses attempts that disagree with the target and an unresolved attempt of
    an ordinary rental.
    """
    native = target.identity.native_id
    key = (target.identity.provider, target.kind.value, target.label)
    rows = db.execute(
        "SELECT a.attempt_id, a.label, a.candidate_id, o.origin_installation "
        "FROM attempt a JOIN operation o USING (op_id) WHERE a.provider = ? "
        "AND a.kind = ? AND a.status IN ('unconfirmed', 'unclear') "
        "AND (a.label = ? OR a.candidate_id = ?)",
        (*key, native),
    ).fetchall()
    if any(r[1] != target.label or r[2] not in (None, native) for r in rows):
        raise StateError(rm.CONFLICT)
    if not rows:
        return None
    if not recovering or len(rows) != 1 or rows[0][3] == stamp(db).installation_id:
        raise StateError(rm.ORDINARY)
    return str(rows[0][0])
