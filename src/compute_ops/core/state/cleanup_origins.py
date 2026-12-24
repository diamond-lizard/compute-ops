#!/usr/bin/env python3
# Load the original creations of one failed rental from durable evidence.
"""Origins ignore the current provider inventory and any later restored consent."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.unseen_queries import ORIGINS
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3


@dataclass(frozen=True, slots=True)
class Origin:
    """One original creation, including uncertainty after a fresh volume is gone."""

    attempt_id: str
    label: str
    identity: ResourceId | None
    gone: bool
    exhausted: bool
    candidate: ResourceId | None = None
    # An instance whose record an operator forgot; nothing proves it gone.
    forgotten: bool = False


def origins(db: sqlite3.Connection, op_id: str) -> dict[ResourceKind, Origin]:
    """Return each confirmed or uncertain creation of the operation by kind."""
    rows = db.execute(ORIGINS, (op_id,))
    return {
        ResourceKind(kind): Origin(
            attempt_id,
            label,
            ResourceId(provider, native) if native is not None else None,
            gone is not None,
            outcome == "exhausted",
            ResourceId(provider, unproven) if unproven is not None else None,
            bool(forgotten),
        )
        for (
            kind,
            attempt_id,
            label,
            provider,
            native,
            gone,
            outcome,
            unproven,
            forgotten,
        ) in rows
    }
