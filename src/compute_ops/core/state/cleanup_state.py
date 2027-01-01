#!/usr/bin/env python3
# Reconstruct cleanup solely from the failed rental's original evidence.
"""Select planned work independently of the current provider's occupants."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.cleanup_origins import origins
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.cleanup_origins import Origin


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
    existing: ResourceId | None = None

    @property
    def first(self) -> ResourceKind | None:
        """A surviving instance blocks the volume even after its budget runs out.

        A volume settled or kept for good is never a target again.
        """
        machine = self.instance
        if machine and machine.identity and not (machine.gone or machine.forgotten):
            return ResourceKind.INSTANCE
        if (
            self.volume
            and self.volume_policy not in ("settled", "retired")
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


def cleanup_state(db: sqlite3.Connection, op_id: str) -> Cleanup:
    """Load one rental under its originating installation, never restored consent."""
    row = db.execute(
        "SELECT provider, cleanup_limit, cleanup_wait_s, cleanup_policy, "
        "volume_cleanup, attachment, existing_volume_id FROM rental "
        "JOIN operation USING (op_id) "
        "JOIN installation ON origin_installation = installation_id "
        "WHERE op_id = ? AND retained_at IS NULL AND cleanup_policy <> 'retired'",
        (op_id,),
    ).fetchone()
    if row is None:
        message = "No current rental authority for this operation"
        raise StateError(message)
    found = origins(db, op_id)
    return Cleanup(
        op_id,
        row[0],
        DeleteBudget(row[1], row[2]),
        found.get(ResourceKind.INSTANCE),
        found.get(ResourceKind.VOLUME) if row[5] == "fresh" else None,
        row[3],
        row[4],
        ResourceId(row[0], row[6]) if row[5] == "existing" else None,
    )
