#!/usr/bin/env python3
# Send a delivery's volume and instance creates, each only on exactly accepted terms.
"""Every recheck follows its wait and precedes the next durable attempt."""

from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.rent_orders import InstanceOrder, VolumeOrder
from compute_ops.core.rent_recheck import check, named, recheck
from compute_ops.core.rental_selection_capacity import Confirmed
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import CreateOutcome, Unidentified
    from compute_ops.core.rent_flow import Flow
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId


def make_volume(flow: Flow) -> CreateOutcome:
    """Create the fresh volume once; only a proven rate rejection can continue."""

    def send(attempt: Attempt, /) -> ResourceId | Unidentified:
        order = VolumeOrder(attempt, flow.current)
        return flow.sent.create(attempt, partial(flow.ports.send_volume, order))

    again = partial(recheck, flow, flow.first, None)
    return create_attempt(flow.run, send, flow.ports.lookup, flow.ports.waiting, again)


def make_instance(flow: Flow) -> CreateOutcome:
    """Create the instance once, with exactly the attachment the state recorded."""
    made, run = flow.volume, flow.run
    fresh = Confirmed(made.target.identity, run.attempt.op_id) if made else None
    if fresh is not None:
        name = named(flow, flow.plan.terms)
        check(flow, fresh)
        run.dispatch(flow.plan.terms, name)

    def send(attempt: Attempt, /) -> ResourceId | Unidentified:
        plan, attached = flow.current, run.attached()
        if attached != (plan.volume.attach if plan.volume else None):
            message = "The recorded attachment is not the accepted volume"
            raise StateError(message)
        order = InstanceOrder(attempt, plan, plan.request.image, attached)
        return flow.sent.create(attempt, partial(flow.ports.send_instance, order))

    again = partial(recheck, flow, flow.plan.terms, fresh)
    return create_attempt(run, send, flow.ports.lookup, flow.ports.waiting, again)
