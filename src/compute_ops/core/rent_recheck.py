#!/usr/bin/env python3
# Hold each later create of a delivery to exactly the accepted terms.
"""Reads only; a refusal here sends nothing."""

from typing import TYPE_CHECKING

from compute_ops.core.name_choice import NameRefusedError, choose_name
from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_types import Refusal, SelectionError, refuse
from compute_ops.core.state.creation_request import CreateRequest
from compute_ops.core.state.pin_slots import inspect_pins

if TYPE_CHECKING:
    from compute_ops.core.rent_flow import Flow
    from compute_ops.core.rental_selection_capacity import Confirmed
    from compute_ops.core.state.names import CheckedName
    from compute_ops.core.state.terms import Quote


def check(flow: Flow, fresh: Confirmed | None) -> None:
    """Select again and refuse unless terms, key and volume are unchanged."""
    plan, ask = flow.plan, flow.plan.request
    now = select_rental(flow.access, flow.selection, ask, accepted=plan, fresh=fresh)
    old, new = plan.volume, now.volume
    held = old and (old.terms, fresh.volume if fresh else old.attach)
    seen = new and (new.terms, new.attach)
    kept = (now.request, now.policy, now.key, now.terms, seen)
    if kept != (ask, plan.policy, plan.key, plan.terms, held):
        refuse(Refusal.CHANGED, "accepted terms, key or volume changed; nothing sent")
    flow.current, flow.run.proof = (now if fresh else flow.current), now.proof


def named(flow: Flow, quote: Quote) -> CheckedName:
    """Choose a free name for one later create of this delivery."""
    root, names = flow.run.owner.root, flow.ports.names
    provider, prefix = flow.run.proof.provider, flow.plan.policy.prefix
    return choose_name(root, names, provider, quote.kind, prefix)


def recheck(flow: Flow, quote: Quote, fresh: Confirmed | None) -> CreateRequest | None:
    """Wait once, recheck the plan on the confirmed volume, decline on refusal."""
    waiting = flow.ports.waiting
    waiting.sleep(waiting.interval_seconds)
    try:
        name = named(flow, quote)
        check(flow, fresh)
    except (SelectionError, NameRefusedError) as error:
        flow.declined = str(error)
        return None
    return CreateRequest(quote, inspect_pins(flow.run.owner.root / "active"), name)
