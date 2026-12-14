#!/usr/bin/env python3
# Reconstruct cleanup solely from the failed rental's original evidence.
"""Select planned work independently of the current provider's occupants."""

import sqlite3
from dataclasses import dataclass

from vast_engine.identity import ResourceId, ResourceKind
from vast_engine.state.deletion_types import DeleteBudget
from vast_engine.state.schema import StateError


@dataclass(frozen=True, slots=True)
class Origin:
    """One original creation, including uncertainty after a fresh volume is gone."""

    attempt_id: str
    label: str
    identity: ResourceId | None
    gone: bool
    exhausted: bool


@dataclass(frozen=True, slots=True)
class Cleanup:
    """Only confirmed results can be deletion targets, never an attached stranger."""

    op_id: str
    provider: str
    budget: DeleteBudget
    instance: Origin | None
    volume: Origin | None
    policy: str
    volume_policy: str

    @property
    def first(self) -> ResourceKind | None:
        """A surviving instance blocks the volume even after its budget runs out."""
        if self.instance and self.instance.identity and not self.instance.gone:
            return ResourceKind.INSTANCE
        if (
            self.volume
            and self.volume.identity
            and not self.volume.gone
            and not self.volume.exhausted
        ):
            return ResourceKind.VOLUME
        return None

    @property
    def uncertain(self) -> bool:
        """No resource ID can be inferred from an unresolved create."""
        return any(
            x is not None and x.identity is None for x in (self.instance, self.volume)
        )


def _origins(db: sqlite3.Connection, op_id: str) -> dict[ResourceKind, Origin]:
    rows = db.execute(
        "SELECT a.kind, a.attempt_id, a.label, a.provider, a.result_id, a.gone_at, "
        "d.outcome FROM attempt a LEFT JOIN deletion d USING (op_id, kind) "
        "WHERE a.op_id = ? AND a.status IN ('confirmed', 'unconfirmed', 'unclear')",
        (op_id,),
    )
    return {
        ResourceKind(kind): Origin(
            attempt_id,
            label,
            ResourceId(provider, native) if native is not None else None,
            gone is not None,
            outcome == "exhausted",
        )
        for kind, attempt_id, label, provider, native, gone, outcome in rows
    }


def cleanup_state(db: sqlite3.Connection, op_id: str) -> Cleanup:
    """Load one rental under its originating installation, never restored consent."""
    row = db.execute(
        "SELECT provider, cleanup_limit, cleanup_wait_s, cleanup_policy, "
        "volume_cleanup, attachment FROM rental JOIN operation USING (op_id) "
        "JOIN installation ON origin_installation = installation_id "
        "WHERE op_id = ? AND retained_at IS NULL AND cleanup_policy <> 'retired'",
        (op_id,),
    ).fetchone()
    if row is None:
        message = "No current rental authority for this operation"
        raise StateError(message)
    origins = _origins(db, op_id)
    return Cleanup(
        op_id,
        row[0],
        DeleteBudget(row[1], row[2]),
        origins.get(ResourceKind.INSTANCE),
        origins.get(ResourceKind.VOLUME) if row[5] == "fresh" else None,
        row[3],
        row[4],
    )
