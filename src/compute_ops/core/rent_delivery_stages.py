#!/usr/bin/env python3
# Share the first quote and the reports of a delivery.
"""Nothing here sends to a provider; it only reads state and describes it."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.rent_delivery_types import Delivery
from compute_ops.core.rental_cleanup_lookup import read_work
from compute_ops.core.rental_resource_report import Holding, resources
from compute_ops.core.state.cleanup import key_unchecked
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.readiness import readiness
from compute_ops.core.volume_order_text import AFTER_USER, advice, after_held
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.rent_delivery_types import Status
    from compute_ops.core.rent_flow import Flow
    from compute_ops.core.rental_resource_report import ResourceReport
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount


def first_quote(plan: PreparedRental) -> Quote:
    """Return the accepted terms of the first create; a fresh volume comes first."""
    choice = plan.volume
    if choice is not None and choice.attach is None and choice.terms is not None:
        return choice.terms
    return plan.terms


def who(proof: VerifiedAccount) -> tuple[str, str]:
    """Return the provider and account a proof speaks for."""
    return proof.provider, proof.account_id


def unresolved_create(flow: Flow) -> bool:
    """Say whether an unresolved creation leaves the cleanup to a later recovery.

    Reads the state; a failure to read it is raised.
    """
    return flow.original is None and read_work(flow.run).uncertain


def key_pending(flow: Flow) -> bool:
    """Say whether the saved host key may still prove this instance ready.

    Reads the state; a failure to read it is raised.
    """
    made = flow.sent.creates.get(ResourceKind.INSTANCE)
    if made is None or made.identity is None:
        return False
    with installation(flow.run.owner.root) as tree, snapshot(tree) as db:
        return key_unchecked(db, readiness(db, flow.run.attempt.attempt_id))


def level(facts: Readiness) -> str:
    """Say which mount evidence level was durably achieved."""
    return f"mount evidence: {facts.achieved.value if facts.achieved else 'none'}"


def detail(why: str, reports: tuple[ResourceReport, ...], command: str) -> str:
    """Name the failure, what each resource still is, and how to delete it."""
    after, parts = after_held(reports), [why]
    for r in reports:  # the instance first, each followed by its own command
        parts.append(r.detail)
        if r.holding is Holding.SURVIVING and (found := r.identity) is not None:
            step = advice(Target(found, r.kind), command, after)
            parts += [] if step in r.detail or AFTER_USER in r.detail else [step]
    return "; ".join(parts)


def hold(
    flow: Flow,
    status: Status,
    why: str,
    *,
    unresolved: Unresolved | None = None,
    failure: ProviderFailure | None = None,
) -> Delivery:
    """Report what the rental still holds; nothing is looked up or deleted."""
    command = flow.access.tool.command_name
    reports = resources(read_work(flow.run), command)
    return Delivery(
        status,
        detail(why, reports, command),
        volume=flow.volume,
        unresolved=unresolved,
        failure=failure,
        resources=reports,
    )
