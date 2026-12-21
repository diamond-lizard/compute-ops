#!/usr/bin/env python3
# Look up releases of exactly the labels a listing showed, in one short read.
"""Bounded by the listing, never by history; a changed stamp refuses the result."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.resource_keys import kinds
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.release_evidence import released_labels
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

    from compute_ops.core.reports.inventory_results import ProviderInventory
    from compute_ops.core.state.release_evidence import LabelKey, ReleasedLabel
    from compute_ops.core.state.snapshots import ReportEvidence


def _keys(provider: ProviderInventory) -> Iterator[LabelKey]:
    rows = ((kind, row) for kind, result in kinds(provider) for row in result.rows)
    for kind, row in rows:
        if row.label is not None:
            yield (provider.name, kind, row.label)


def label_keys(providers: Sequence[ProviderInventory]) -> tuple[LabelKey, ...]:
    """Distinct labelled live rows of bound providers; unbound ones have no releases."""
    wanted = (
        key for provider in providers if provider.bound for key in _keys(provider)
    )
    return tuple(dict.fromkeys(wanted))


def released(
    root: Path, before: ReportEvidence, providers: Sequence[ProviderInventory]
) -> tuple[ReleasedLabel, ...]:
    """Read matching releases in the frame observed before the listing, or refuse."""
    keys = label_keys(providers)
    if not keys:
        return ()
    with installation(root) as tree, snapshot(tree) as db:
        if stamp(db) != before.observed:
            message = "Installation or local evidence changed; refresh observations"
            raise StateError(message)
        return released_labels(db, keys)
