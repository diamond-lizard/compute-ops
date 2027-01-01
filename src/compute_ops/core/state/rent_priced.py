#!/usr/bin/env python3
# Imported by the rent price refusal: find a live damaged saved instance price.
"""Only a new rental is refused; the price of nothing gone or released counts."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.damaged_price import saved_price
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.terms import Applicability

if TYPE_CHECKING:
    from pathlib import Path

# Unsettled creations, and recorded instances not proven gone, oldest first. Such
# an operation is never archived. A missing terms row is left to other guards.
_LIVE: Final = (
    "SELECT a.attempt_id, t.hourly_rate, t.inbound_mode, t.inbound_rate, "
    "t.outbound_mode, t.outbound_rate "
    "FROM attempt a JOIN instance_terms t USING (attempt_id) "
    "WHERE a.status IN ('unconfirmed', 'unclear') OR "
    "(a.status = 'confirmed' AND a.gone_at IS NULL AND EXISTS "
    "(SELECT 1 FROM resource s WHERE s.attempt_id = a.attempt_id)) "
    "ORDER BY a.created_at, a.attempt_id"
)


def _damaged(hourly: object, *sides: tuple[object, object]) -> bool:
    published = Applicability.PUBLISHED.value
    return saved_price(hourly) is None or any(
        mode == published and saved_price(rate) is None for mode, rate in sides
    )


def damaged_attempt(root: Path) -> str | None:
    """Name the oldest live or unsettled instance attempt with a damaged price."""
    with installation(root) as tree, snapshot(tree) as db:
        rows = db.execute(_LIVE)
        found = (r[0] for r in rows if _damaged(r[1], (r[2], r[3]), (r[4], r[5])))
        return next(found, None)
