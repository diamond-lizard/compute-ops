#!/usr/bin/env python3
# Deliver one accepted rental: fresh volume, instance, readiness, one owner.
"""Runs under the caller's writer; the rental's operation lock ends with it."""

from typing import TYPE_CHECKING

from compute_ops.core import rent_delivery_reasons as said
from compute_ops.core import rent_delivery_stages as stage
from compute_ops.core.create_attempt_lookup import require_bounds
from compute_ops.core.create_attempt_types import Created, Unresolved
from compute_ops.core.rent_delivery_failure import abort
from compute_ops.core.rent_delivery_types import Delivery, Status
from compute_ops.core.rent_dispatch import Flow, make_instance, make_volume
from compute_ops.core.rental_readiness import ready_rental
from compute_ops.core.rental_sighting import sighting
from compute_ops.core.rental_start import begin_locked_rental
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import RateWindow, Refused
    from compute_ops.core.rent_delivery_types import DeliveryPorts
    from compute_ops.core.rental_selection_ports import SelectionPorts
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.exposure import ExposureReview
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess


def _stopped(
    flow: Flow, outcome: Unresolved | Refused | RateWindow, kind: ResourceKind
) -> Delivery:
    if isinstance(outcome, Unresolved):
        status = Status[f"UNRESOLVED_{kind.name}"]
        why = said.unresolved_reason(flow.run.attempt.provider, outcome, kind)
        clean = isinstance(outcome.observation, CompleteNegative)
        if kind is ResourceKind.INSTANCE and clean:
            return abort(flow, status, why, original=outcome)
        return stage.hold(flow, status, why, unresolved=outcome)
    why = flow.declined or f"the provider refused the create ({outcome.failure.cause})"
    if flow.volume is None:
        return stage.hold(flow, Status.REFUSED, why, failure=outcome.failure)
    return abort(flow, Status.REFUSED, why, failure=outcome.failure)


def _forward(flow: Flow) -> Delivery:
    if flow.first.kind is ResourceKind.VOLUME:
        made = make_volume(flow)
        if not isinstance(made, Created):
            return _stopped(flow, made, ResourceKind.VOLUME)
        flow.volume = made.resource
    sent = make_instance(flow)
    if not isinstance(sent, Created):
        return _stopped(flow, sent, ResourceKind.INSTANCE)
    ports, resource = flow.ports, sent.resource
    target = sighting(flow.run, ports.target, resource)
    facts = ready_rental(flow.run, resource, target, ports.readiness(resource))
    text = f"ready; {stage.level(facts)}"
    return Delivery(Status.READY, text, resource, flow.volume, facts)


def _guarded(flow: Flow) -> Delivery:
    try:
        return _forward(flow)
    except KeyboardInterrupt as error:
        if flow.cleaning:
            raise
        return abort(flow, Status.INTERRUPTED, said.interrupted_reason(error))
    except stage.CLASSIFIED as error:
        if flow.cleaning:
            raise
        return abort(flow, Status.FAILED, stage.reason(error))


def deliver(  # noqa: PLR0913, PLR0917
    owner: WriterLock,
    access: StateAccess,
    plan: PreparedRental,
    selection: SelectionPorts,
    ports: DeliveryPorts,
    exposure: ExposureReview | None,
) -> Delivery:
    """Create, ready and on failure clean up one rental; begin needs plan.observed."""
    require_bounds(ports.waiting)
    first = stage.first_quote(plan)
    start = begin_locked_rental(
        owner,
        access,
        plan.proof,
        plan.policy,
        first,
        check=lambda: None,
        exposure=exposure,
        expected=plan.observed,
    )
    with start as (run, _):
        run.progress = ports.waiting.progress
        return _guarded(Flow(run, access, selection, ports, plan, first, plan))
