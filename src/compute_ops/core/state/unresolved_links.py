#!/usr/bin/env python3
# Name the unresolved attempts which a live resource may belong to.
"""A candidate another attempt is confirmed with no longer links anything."""

from typing import TYPE_CHECKING, NamedTuple

from compute_ops.core.state.candidates import owned_elsewhere

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.identity import ResourceId, ResourceKind


class Linked(NamedTuple):
    """An unresolved attempt linked to a target, with a candidate which counts."""

    attempt_id: str
    label: str
    candidate_id: str | None
    origin_installation: str


def unresolved_for(
    db: sqlite3.Connection,
    identity: ResourceId,
    kind: ResourceKind,
    label: str | None,
) -> tuple[Linked, ...]:
    """Name the unresolved attempts with this label, or with its ID as candidate.

    A volume create reply may have named an ID instead of a candidate.
    """
    provider, native = identity.provider, identity.native_id
    rows = db.execute(
        "SELECT a.attempt_id, a.label, COALESCE(a.candidate_id, v.named_id), "
        "o.origin_installation FROM attempt a JOIN operation o USING (op_id) "
        "LEFT JOIN volume_terms v ON v.attempt_id = a.attempt_id WHERE a.provider = ? "
        "AND a.kind = ? AND a.status IN ('unconfirmed', 'unclear') "
        "AND (a.label = ? OR COALESCE(a.candidate_id, v.named_id) = ?) "
        "ORDER BY a.attempt_id",
        (provider, kind.value, label, native),
    ).fetchall()
    found: list[Linked] = []
    for attempt_id, own, candidate, origin in rows:
        claimed = owned_elsewhere(db, attempt_id, provider, kind.value, candidate)
        counted = None if claimed else candidate
        if own == label or counted == native:
            found.append(Linked(attempt_id, own, counted, origin))
    return tuple(found)
