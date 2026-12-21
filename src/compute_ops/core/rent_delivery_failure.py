#!/usr/bin/env python3
# Settle a failed or interrupted delivery through the existing cleanup services.
"""Cleanup runs once, under the held lock, after the account is verified afresh."""

from typing import TYPE_CHECKING

from compute_ops.core.readiness_terms import read_terms
from compute_ops.core.rent_delivery_stages import detail, hold, level, reason, who
from compute_ops.core.rent_delivery_types import Delivery, Status
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.rental_cleanup_lookup import read_work
from compute_ops.core.rental_cleanup_work import recover_one
from compute_ops.core.rental_selection_key import verified_account
from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.rent_dispatch import Flow
    from compute_ops.core.rental_cleanup_report import CleanupResult
    from compute_ops.core.rental_resource_report import ResourceReport
    from compute_ops.providers.base.provider_failures import ProviderFailure

type Cleaned = tuple[CleanupResult | None, tuple[ResourceReport, ...], bool]


def _session(flow: Flow) -> Resolved | str:
    """Verify the account now, then resolve its deletion session, or say why not."""
    sel = flow.selection
    try:
        proof = verified_account(flow.access.root, sel.check_access, sel.name)
    except (SelectionError, ProviderCallError) as error:
        return f"the account could not be verified now ({reason(error)})"
    if who(proof) != who(flow.run.proof):
        return "the verified account is not this rental's account"
    held = flow.ports.session(proof)
    if held is None or who(held.proof) != who(proof):
        return "no deletion session exists for that exact account"
    return held


def _clean(flow: Flow, held: Resolved, original: Unresolved | None) -> Cleaned:
    """Run the existing ordered cleanup; return its result, reports and readiness."""
    run, ports = flow.run, flow.ports
    sleep, reader = ports.waiting.sleep, ports.readiness.boot.reader
    if original is not None:
        result = cleanup_rental(run, ports.lookup, held, sleep, original=original)
        return result, result.resources, result.ready
    seen = recover_one(run, ports.lookup, held, reader, sleep)
    done = seen.completed or bool(seen.cleanup and seen.cleanup.ready)
    return seen.cleanup, seen.resources, done


def _settled(flow: Flow, result: CleanupResult | None) -> Delivery:
    """Report readiness proven before the failure; only its bookkeeping settled."""
    root, attempt = flow.run.owner.root, flow.run.attempt.attempt_id
    facts = read_terms(root, attempt).facts
    with installation(root) as tree, snapshot(tree) as db:
        found = recorded(db, facts.instance, ResourceKind.INSTANCE)
    text = f"readiness was already complete; {level(facts)}"
    return Delivery(Status.READY, text, found, flow.volume, facts, cleanup=result)


def abort(
    flow: Flow,
    status: Status,
    why: str,
    *,
    original: Unresolved | None = None,
    failure: ProviderFailure | None = None,
) -> Delivery:
    """Clean up once under W and O; an unresolved creation is only reported."""
    flow.cleaning = True
    uncertain = original is None and read_work(flow.run).uncertain
    held = "an unresolved creation is left to recovery" if uncertain else _session(flow)
    if isinstance(held, str):
        text = f"{why}; {held}; nothing was deleted"
        return hold(flow, status, text, unresolved=original, failure=failure)
    result, reports, done = _clean(flow, held, original)
    if done:
        return _settled(flow, result)
    text = detail(why, reports, flow.access.tool.command_name)
    return Delivery(
        status,
        text,
        volume=flow.volume,
        unresolved=original,
        failure=failure,
        cleanup=result,
        resources=reports,
    )
