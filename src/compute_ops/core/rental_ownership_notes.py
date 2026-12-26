#!/usr/bin/env python3
# Imported by rental selection's state check: what to warn about a chosen volume.
"""Notes rest on the local record and the volume's label; they refuse nothing."""

from typing import TYPE_CHECKING

from compute_ops.core.labels import parse_label
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.identity import ResourceId


def ownership_warnings(
    db: sqlite3.Connection, ref: ResourceId, label: str | None, prefix: str
) -> tuple[str, ...]:
    """Say when a volume has no local record or was not shown to be tool-made."""
    name, found = f"volume {ref.provider}:{ref.native_id}", []
    if recorded(db, ref, ResourceKind.VOLUME) is None:
        found.append(f"{name} has no record in this state")
    if label is None or parse_label(prefix, label) is None:
        found.append(f"{name} was not shown to be created by this tool")
    return tuple(found)
