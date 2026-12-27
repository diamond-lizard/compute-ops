#!/usr/bin/env python3
# Settle a failed or interrupted delivery through the existing cleanup services.
"""Cleanup runs once, under the held lock; if it fails that is reported too."""

from typing import TYPE_CHECKING

from compute_ops.core.rent_delivery_cleanup import clean, session
from compute_ops.core.rent_delivery_lost import lost, not_destroyed
from compute_ops.core.rent_delivery_proven import proven_facts, ready_anyway, settled
from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.rent_delivery_stages import detail, hold
from compute_ops.core.rent_delivery_types import Delivery
from compute_ops.core.rental_cleanup_lookup import read_work

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.rent_delivery_types import Status
    from compute_ops.core.rent_flow import Flow
    from compute_ops.providers.base.provider_failures import ProviderFailure


def _cleaned(
    flow: Flow,
    status: Status,
    why: str,
    original: Unresolved | None,
    failure: ProviderFailure | None,
) -> Delivery:
    """Verify the account, clean up and word the result; any step may raise."""
    uncertain = original is None and read_work(flow.run).uncertain
    held = "an unresolved creation is left to recovery" if uncertain else session(flow)
    if isinstance(held, str):
        if flow.facts is not None:
            return ready_anyway(flow, f"{why}; {held}")
        text = f"{why}; {held}; nothing was deleted"
        return hold(flow, status, text, unresolved=original, failure=failure)
    result, reports, done, pin = clean(flow, held, original)
    if done or flow.facts is not None:  # an interrupt may follow the completion
        flow.proven = True
        return settled(flow, result)
    command = flow.access.tool.command_name
    if pin:
        why = f"{why}; {not_destroyed(flow.sent, pin, command)}"
    return Delivery(
        status,
        detail(why, reports, command),
        volume=flow.volume,
        unresolved=original,
        failure=failure,
        cleanup=result,
        resources=reports,
    )


def abort(
    flow: Flow,
    status: Status,
    why: str,
    *,
    original: Unresolved | None = None,
    failure: ProviderFailure | None = None,
) -> Delivery:
    """Clean up once under W and O; an unresolved creation is only reported.

    An error from the cleanup itself is not raised: the result then names what
    may still exist, from memory, and what to do about it. A rental proven
    ready stays ready.
    """
    flow.cleaning = True
    flow.sent.noted(flow.run.unsaved)
    flow.facts = proven_facts(flow)
    try:
        return _cleaned(flow, status, why, original, failure)
    except Exception as error:  # noqa: BLE001 - whatever stopped it is reported
        flow.sent.noted(flow.run.unsaved)
        flow.facts = flow.facts or proven_facts(flow)
        if flow.proven or flow.facts is not None:
            return ready_anyway(flow, f"{why}; {reason(error)}")
        text = lost(why, error, flow.sent, flow.access.tool.command_name)
        return Delivery(
            status, text, volume=flow.volume, unresolved=original, failure=failure
        )
