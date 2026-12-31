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
from compute_ops.core.rent_delivery_guard import guarded
from compute_ops.core.rent_delivery_lost import unreleased
from compute_ops.core.rent_delivery_stopped import stopped
from compute_ops.core.rent_delivery_types import Delivery, Status
from compute_ops.core.rent_dispatch import make_instance, make_volume
from compute_ops.core.rent_flow import Flow
from compute_ops.core.rental_readiness import ready_rental
from compute_ops.core.rental_sighting import sighting
from compute_ops.core.rental_start import begin_locked_rental
from compute_ops.core.terms_check import terms_check
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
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
    ports.notice(said.recorded_notice(resource, flow.plan))
    target = sighting(flow.run, ports.target, resource, check)
    ready = ports.readiness(resource, check)
    facts = ready_rental(flow.run, resource, target, ready, flow.unstarted)
    text = f"ready; {stage.level(facts)}"
    return Delivery(Status.READY, text, resource, flow.volume, facts)


def _forward(flow: Flow) -> Delivery:
    if flow.first.kind is ResourceKind.VOLUME:
        made = make_volume(flow)
        if not isinstance(made, Created):
            return stopped(flow, made, ResourceKind.VOLUME)
        flow.volume = made.resource
        flow.sent.identified(ResourceKind.VOLUME, made.resource.target.identity)
    sent = make_instance(flow)
    if not isinstance(sent, Created):
        return stopped(flow, sent, ResourceKind.INSTANCE)
    resource, command = sent.resource, flow.access.tool.command_name
    quote, ref = flow.run.attempt.quote, resource.target.identity
    flow.sent.identified(ResourceKind.INSTANCE, ref)
    flow.instance = resource
    check = terms_check(quote, ref, command, flow.ports.warn)
    done = guarded(flow, partial(_ready, flow, resource, check))
    return replace(done, compared=check.comparison, startup=flow.startup)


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
        names=ports.names,
        exposure=exposure,
        expected=plan.observed,
    )
    done: Delivery | None = None
    try:
        with start as (run, _):
            run.progress = ports.waiting.progress
            flow = Flow(run, access, selection, ports, plan, first, plan)
            done = guarded(flow, partial(_forward, flow))
    except Exception as error:
        if done is None:
            raise
        name = access.tool.command_name
        return unreleased(done, error, name, flow.sent.named())
    return done
