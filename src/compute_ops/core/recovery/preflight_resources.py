#!/usr/bin/env python3
# Read recorded resources and the accepted terms of their creating attempts.
"""A resource whose terms fail keeps its record; the failure is a TERMS gap."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.preflight_gap_types import GapSection
from compute_ops.core.recovery.preflight_gaps import READ_ERRORS
from compute_ops.core.recovery.preflight_rows import Row, built, rows_of
from compute_ops.core.recovery.preflight_types import ResourceTerms
from compute_ops.core.state.damaged_price import require_priced
from compute_ops.core.state.resources import Provenance, Resource, Target
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import ResourceId, ResourceKind, nonempty_text

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.recovery.preflight_gaps import Gaps

_RESOURCES: Final = (
    "SELECT provider, kind, native_id, label, provenance, recorded_at, "
    "attempt_id, slot FROM resource ORDER BY provider, kind, native_id"
)


def _resource(row: Row) -> Resource:
    identity = ResourceId(
        nonempty_text(row[0], "provider"), nonempty_text(row[2], "native ID")
    )
    target = Target(
        identity,
        ResourceKind(nonempty_text(row[1], "kind")),
        nonempty_text(row[3], "label"),
    )
    attempt = None if row[6] is None else nonempty_text(row[6], "attempt ID")
    slot = None if row[7] is None else checked_integer(row[7], minimum=1)
    recorded = checked_integer(row[5])
    return Resource(
        target, Provenance(nonempty_text(row[4], "provenance")), recorded, attempt, slot
    )


def _charges(
    db: sqlite3.Connection, found: tuple[Resource, ...], gaps: Gaps
) -> tuple[ResourceTerms, ...]:
    kept: list[ResourceTerms] = []
    for resource in found:
        try:
            quote = accepted_terms(db, resource)
            require_priced(quote, resource.attempt_id)
            kept.append(ResourceTerms(resource=resource, quote=quote))
        except READ_ERRORS as error:
            gaps.add(GapSection.TERMS, error, resource.attempt_id)
    return tuple(kept)


def read_resources(
    db: sqlite3.Connection, gaps: Gaps
) -> tuple[tuple[Resource, ...], tuple[ResourceTerms, ...]]:
    """Read recorded resources and, separately, each one's accepted terms."""
    rows = rows_of(db, _RESOURCES, GapSection.RESOURCES, gaps)
    found = built(rows, _resource, GapSection.RESOURCES, gaps)
    return found, _charges(db, found, gaps)
