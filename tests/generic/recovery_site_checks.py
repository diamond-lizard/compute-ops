#!/usr/bin/env python3
# Inspect and complete the restoration recovery of a disposable destruction site.
"""Reads use short snapshots; completion goes through the public gate."""

from typing import TYPE_CHECKING

from state_fixtures import viewed

from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.recovery import require_recovery
from compute_ops.core.state.recovery_assessment import Assessment, complete_recovery
from compute_ops.core.state.recovery_checks import require_settled

if TYPE_CHECKING:
    from destroy_support import Site


def disposals(place: Site) -> list[str]:
    """List the native ID of every disposal the recovery audit recorded."""
    with viewed(place.bound.root) as db:
        rows = db.execute(
            "SELECT native_id FROM restoration_action WHERE action = 'dispose'"
        )
        return [row[0] for row in rows]


def require_settled_site(place: Site) -> None:
    """Fail unless nothing local still blocks the end of the recovery."""
    with viewed(place.bound.root) as db:
        require_settled(db)


def complete(place: Site) -> None:
    """Finish the pending recovery with a clean, complete assessment."""
    account = place.bound.account
    with (
        writer(place.bound.root) as owner,
        installation(owner.root, owner) as tree,
        connection(tree.path, tree) as db,
    ):
        current = require_recovery(db).current
        found = Assessment(
            observed=current,
            configured=frozenset({account.provider}),
            accounts=(account,),
            complete=True,
            blockers=frozenset(),
            findings=frozenset(),
        )
        complete_recovery(db, found, 3000)
