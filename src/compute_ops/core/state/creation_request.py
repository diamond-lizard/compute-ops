#!/usr/bin/env python3
# Prepare a request after checking terms and inspecting pin storage under lock.
"""Combine current preflight inputs without storing filesystem snapshots in SQL."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.pin_allocation import next_slot
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.volume_risk import require_reusable
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.exposure import ExposureReview
    from compute_ops.core.state.names import CheckedName
    from compute_ops.core.state.pin_slots import PinInventory
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class CreateRequest:
    """Supply exposure evidence only for admission, never to permit attachment."""

    quote: Quote
    pins: PinInventory
    name: CheckedName
    exposure: ExposureReview | None = None

    def authorized_attachment(
        self,
        db: sqlite3.Connection,
        proof: VerifiedAccount,
        op_id: str,
    ) -> tuple[str | None, str | None]:
        """Check the rental owner before considering any dispatch or attachment."""
        row = db.execute(
            "SELECT attachment, existing_volume_id, provider FROM rental "
            "JOIN operation USING (op_id) WHERE op_id = ?",
            (op_id,),
        ).fetchone()
        if row is None:
            message = "Unknown rental for dispatch"
            raise StateError(message)
        mode, existing, provider = row
        authorize(db, proof, provider)
        next_slot(db, self.pins)
        if self.quote.kind is ResourceKind.VOLUME:
            _require_fresh(mode)
            return None, None
        if mode == "none":
            return None, None
        if mode == "existing":
            require_reusable(db, ResourceId(provider, existing))
            return existing, None
        volume = db.execute(
            "SELECT a.result_id, a.attempt_id FROM attempt AS a JOIN resource "
            "USING (attempt_id) WHERE op_id = ? AND a.kind = 'volume' "
            "AND status = 'confirmed' AND gone_at IS NULL",
            (op_id,),
        ).fetchone()
        if volume is None:
            message = "Confirm the fresh volume before creating an instance"
            raise StateError(message)
        require_reusable(db, ResourceId(provider, volume[0]), rental_id=op_id)
        return volume[0], volume[1]


def _require_fresh(mode: str) -> None:
    """Never allocate new storage for a rental using an existing volume."""
    if mode != "fresh":
        message = "No fresh volume requested"
        raise StateError(message)
