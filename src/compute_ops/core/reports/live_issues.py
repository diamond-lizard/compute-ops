#!/usr/bin/env python3
# Classify live rows against local records, releases and exhausted deletions.
"""Presence is by ID; ownership is by the tool's label; neither implies the other."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.labels import parse_label
from compute_ops.core.reports.destroy_issues import failed
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.resource_keys import key_of
from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.reports.inventory_results import AccountInventory
    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.release_evidence import ReleasedLabel
    from compute_ops.core.state.snapshots import ReportEvidence

UNRECORDED = "Carries this tool's label but has no local record; inspect it first."
LATE = "Appeared after its attempt was released; this is no permission to delete it."


@dataclass(frozen=True, slots=True)
class Known:
    """Local facts a live row is judged against, indexed once per report."""

    prefix: str
    evidence: ReportEvidence
    recorded: frozenset[Key]
    released: dict[Key, ReleasedLabel]


def known_facts(inventory: AccountInventory, prefix: str) -> Known:
    """Index records, releases and exhausted requests of one inventory."""
    evidence = inventory.evidence
    recorded = frozenset(
        key_of(item.target.identity, item.target.kind)
        for item in evidence.inventory.resources
    )
    released = {(r.provider, r.kind, r.label): r for r in inventory.releases}
    return Known(prefix, evidence, recorded, released)


def _late(known: Known, key: Key, label: str) -> Issue | None:
    found = known.released.get((key[0], key[1], label))
    if found is None:
        return None
    release = found.release
    return Issue(
        IssueType.LATE_RESOURCE,
        provider=key[0],
        kind=key[1],
        ref=ResourceId(key[0], key[2]),
        attempt_id=release.attempt_id,
        label=label,
        at=release.released_at,
        action=f"Released by {release.reason.value}: {LATE}",
    )


def _unrecorded(known: Known, key: Key, label: str) -> Issue | None:
    ref = ResourceId(key[0], key[2])
    owned = parse_label(known.prefix, label) is not None
    creating = any(
        work.creating(ref, key[1], label) for work in known.evidence.operations
    )
    if not owned or key in known.recorded or creating:
        return None
    return Issue(
        IssueType.UNRECORDED_RESOURCE,
        provider=key[0],
        kind=key[1],
        ref=ref,
        label=label,
        action=UNRECORDED,
    )


def present(
    known: Known, live: dict[Key, str | None], asked: dict[Key, Deletion]
) -> Iterator[Issue]:
    """Classify each listed row; one row may be both late and exhausted."""
    for key, label in live.items():
        found = None
        if label is not None:
            found = _late(known, key, label) or _unrecorded(known, key, label)
        if found is not None:
            yield found
        request = asked.get(key)
        if request is None or request.outcome is not DeleteOutcome.EXHAUSTED:
            continue
        # A settled acknowledgement says nothing about spent tries.
        if not (request.acknowledged and request.resolved_at is not None):
            yield failed(request)
