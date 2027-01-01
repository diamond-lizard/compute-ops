#!/usr/bin/env python3
# Imported by rental selection's state check: what records say of a chosen volume.
"""Notes refuse no reuse; a damaged record of the bought terms does, prices apart."""

from typing import TYPE_CHECKING

from compute_ops.core.labels import is_tool_label
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.base.identity import ResourceId


def ownership_warnings(
    db: sqlite3.Connection, ref: ResourceId, label: str | None, prefix: str
) -> tuple[str, ...]:
    """Say when a volume has no local record or was not shown to be tool-made."""
    name, found = f"volume {ref.provider}:{ref.native_id}", []
    if recorded(db, ref, ResourceKind.VOLUME) is None:
        found.append(f"{name} has no record in this state")
    if label is None or not is_tool_label(prefix, label):
        found.append(f"{name} was not shown to be created by this tool")
    return tuple(found)


def bought_terms(db: sqlite3.Connection, ref: ResourceId) -> Quote | None:
    """Return the terms accepted when the recorded volume was bought, if held.

    Raises ``DamagedRecordError`` when the record names an attempt whose terms
    are missing or cannot be read. A damaged storage rate alone is left unknown.
    """
    held = recorded(db, ref, ResourceKind.VOLUME)
    return None if held is None else accepted_terms(db, held)
