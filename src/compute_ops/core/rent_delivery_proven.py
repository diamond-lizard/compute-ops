#!/usr/bin/env python3
# Report a rental whose readiness durable evidence already proves as ready.
"""A later failure to read or settle is noted; it never makes the rental failed."""

from contextlib import suppress
from typing import TYPE_CHECKING

from compute_ops.core.readiness_terms import read_terms
from compute_ops.core.rent_delivery_stages import level
from compute_ops.core.rent_delivery_types import Delivery, Status
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.rent_flow import Flow
    from compute_ops.core.rental_cleanup_report import CleanupResult
    from compute_ops.core.state.readiness import Readiness


def proven_facts(flow: Flow) -> Readiness | None:
    """Read the evidence if it can be read and proves this instance ready."""
    if ResourceKind.INSTANCE in flow.sent.deletes:
        return None
    with suppress(Exception):
        facts = read_terms(flow.run.owner.root, flow.run.attempt.attempt_id).facts
        if facts.ready and facts.gone_at is None:
            return facts
    return None


def settled(flow: Flow, result: CleanupResult | None) -> Delivery:
    """Report readiness proven before the failure; only its bookkeeping settled."""
    root, attempt = flow.run.owner.root, flow.run.attempt.attempt_id
    facts = read_terms(root, attempt).facts
    with installation(root) as tree, snapshot(tree) as db:
        found = recorded(db, facts.instance, ResourceKind.INSTANCE)
    text = f"readiness was already complete; {level(facts)}"
    return Delivery(Status.READY, text, found, flow.volume, facts, cleanup=result)


def ready_anyway(flow: Flow, trouble: str) -> Delivery:
    """Report the proven rental ready from memory, saying what went wrong since."""
    command = flow.access.tool.command_name
    text = (
        "readiness was already complete, but its record could not be read or "
        f"settled afterwards ({trouble}). This rental ({flow.sent.named()}) is "
        f"ready and billing; check `{command} status`"
    )
    return Delivery(Status.READY, text, flow.instance, flow.volume, flow.facts)
