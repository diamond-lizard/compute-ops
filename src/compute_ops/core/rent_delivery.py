#!/usr/bin/env python3
# Deliver one accepted rental: fresh volume, instance, readiness, one owner.
"""Runs under the caller's writer; the rental's operation lock ends with it."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core import rent_delivery_reasons as said
from compute_ops.core import rent_delivery_stages as stage
from compute_ops.core.create_attempt_lookup import require_bounds
from compute_ops.core.create_attempt_types import Created
from compute_ops.core.rent_delivery_failure import abort
from compute_ops.core.rent_delivery_stopped import stopped
from compute_ops.core.rent_delivery_types import Delivery, Status
from compute_ops.core.rent_dispatch import Flow, make_instance, make_volume
from compute_ops.core.rental_readiness import ready_rental
from compute_ops.core.rental_sighting import sighting
from compute_ops.core.rental_start import begin_locked_rental
from compute_ops.core.terms_check import terms_check
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.rent_delivery_types import DeliveryPorts
    from compute_ops.core.rental_selection_ports import SelectionPorts
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.exposure import ExposureReview
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state_access import StateAccess
    from compute_ops.core.terms_check import TermsCheck


def _ready(flow: Flow, resource: Resource, check: TermsCheck) -> Delivery:
    """Wait until the created instance is ready, handing ``check`` every report."""
    ports = flow.ports
    ports.notice(said.recorded_notice(resource, flow.plan.policy))
    target = sighting(flow.run, ports.target, resource, check)
    facts = ready_rental(flow.run, resource, target, ports.readiness(resource, check))
    text = f"ready; {stage.level(facts)}"
    return Delivery(Status.READY, text, resource, flow.volume, facts)


def _forward(flow: Flow) -> Delivery:
    if flow.first.kind is ResourceKind.VOLUME:
        made = make_volume(flow)
        if not isinstance(made, Created):
            return stopped(flow, made, ResourceKind.VOLUME)
        flow.volume = made.resource
    sent = make_instance(flow)
    if not isinstance(sent, Created):
        return stopped(flow, sent, ResourceKind.INSTANCE)
    resource, command = sent.resource, flow.access.tool.command_name
    quote, ref = flow.run.attempt.quote, resource.target.identity
    check = terms_check(quote, ref, command, flow.ports.warn)
    done = _guarded(flow, partial(_ready, flow, resource, check))
    return replace(done, compared=check.comparison)


def _guarded(flow: Flow, step: Callable[[], Delivery]) -> Delivery:
    try:
        return step()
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
        flow = Flow(run, access, selection, ports, plan, first, plan)
        return _guarded(flow, partial(_forward, flow))
