#!/usr/bin/env python3
# Send a delivery's volume and instance creates, each only on exactly accepted terms.
"""Every recheck follows its wait and precedes the next durable attempt."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.rent_delivery_types import InstanceOrder, VolumeOrder
from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_capacity import Confirmed
from compute_ops.core.rental_selection_types import Refusal, SelectionError, refuse
from compute_ops.core.state.creation_request import CreateRequest
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import CreateOutcome, Unidentified
    from compute_ops.core.rent_delivery_types import DeliveryPorts
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.rental_selection_ports import SelectionPorts
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.identity import ResourceId


@dataclass(slots=True)
class Flow:
    """One delivery in progress: run, ports, accepted plan and the latest check."""

    run: RentalRun
    access: StateAccess
    selection: SelectionPorts
    ports: DeliveryPorts
    plan: PreparedRental
    first: Quote
    current: PreparedRental
    volume: Resource | None = None
    declined: str = ""
    cleaning: bool = False


def _check(flow: Flow, fresh: Confirmed | None) -> None:
    plan, ask = flow.plan, flow.plan.request
    now = select_rental(flow.access, flow.selection, ask, accepted=plan, fresh=fresh)
    old, new = plan.volume, now.volume
    held = old and (old.terms, fresh.volume if fresh else old.attach)
    seen = new and (new.terms, new.attach)
    kept = (now.request, now.policy, now.key, now.terms, seen)
    if kept != (ask, plan.policy, plan.key, plan.terms, held):
        refuse(Refusal.CHANGED, "accepted terms, key or volume changed; nothing sent")
    flow.current, flow.run.proof = (now if fresh else flow.current), now.proof


def _recheck(flow: Flow, quote: Quote, fresh: Confirmed | None) -> CreateRequest | None:
    """Wait once, recheck the plan on the confirmed volume, decline on refusal."""
    waiting = flow.ports.waiting
    waiting.sleep(waiting.interval_seconds)
    try:
        _check(flow, fresh)
    except SelectionError as error:
        flow.declined = str(error)
        return None
    return CreateRequest(quote, inspect_pins(flow.run.owner.root / "active"))


def make_volume(flow: Flow) -> CreateOutcome:
    """Create the fresh volume once; only a proven rate rejection can continue."""

    def send(attempt: Attempt, /) -> ResourceId | Unidentified:
        return flow.ports.send_volume(VolumeOrder(attempt, flow.current))

    again = partial(_recheck, flow, flow.first, None)
    return create_attempt(flow.run, send, flow.ports.lookup, flow.ports.waiting, again)


def make_instance(flow: Flow) -> CreateOutcome:
    """Create the instance once, with exactly the attachment the state recorded."""
    made, run = flow.volume, flow.run
    fresh = Confirmed(made.target.identity, run.attempt.op_id) if made else None
    if fresh is not None:
        _check(flow, fresh)
        run.dispatch(flow.plan.terms)

    def send(attempt: Attempt, /) -> ResourceId | Unidentified:
        plan, attached = flow.current, run.attached()
        if attached != (plan.volume.attach if plan.volume else None):
            message = "The recorded attachment is not the accepted volume"
            raise StateError(message)
        order = InstanceOrder(attempt, plan, plan.request.image, attached)
        return flow.ports.send_instance(order)

    again = partial(_recheck, flow, flow.plan.terms, fresh)
    return create_attempt(run, send, flow.ports.lookup, flow.ports.waiting, again)
