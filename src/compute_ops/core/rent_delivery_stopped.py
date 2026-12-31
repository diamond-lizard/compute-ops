#!/usr/bin/env python3
# Settle a delivery whose create did not produce a resource.
"""An unresolved or refused create is held, or what preceded it is cleaned up."""

from typing import TYPE_CHECKING

from compute_ops.core import rent_delivery_reasons as said
from compute_ops.core import rent_delivery_stages as stage
from compute_ops.core.create_attempt_send import stored
from compute_ops.core.create_attempt_types import Unresolved
from compute_ops.core.rent_delivery_failure import abort
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.state.unproven_ids import unproven_id
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import RateWindow, Refused
    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rent_flow import Ended, Flow
    from compute_ops.providers.base.provider_failures import ProviderFailure


def worded(flow: Flow, ended: Ended) -> tuple[str, ProviderFailure | None]:
    """Word what ended a startup; give the failure of a refused create."""
    if isinstance(ended, Exception):
        return said.reason(ended), None
    if isinstance(ended, Unresolved):
        sent = ResourceKind.INSTANCE in flow.sent.creates
        kind = ResourceKind.INSTANCE if sent else ResourceKind.VOLUME
        provider = flow.run.attempt.provider
        held = None if sent else unproven_id(stored(flow.run))
        return said.unresolved_reason(provider, ended, kind, held), None
    cause = ended.failure.cause
    why = flow.declined or f"the provider refused the create ({cause})"
    return why, ended.failure


def stopped(
    flow: Flow, outcome: Unresolved | Refused | RateWindow, kind: ResourceKind
) -> Delivery:
    """Report a create that did not succeed, cleaning up whatever came before."""
    flow.ending = outcome  # kept first, so that an interrupted start still says it
    if isinstance(outcome, Unresolved):
        status = Status[f"UNRESOLVED_{kind.name}"]
        clean = isinstance(outcome.observation, CompleteNegative)
        earned = kind is ResourceKind.INSTANCE and clean
        if earned:  # before the wording, so that an interrupt still cleans with it
            flow.original = outcome
        why, _ = worded(flow, outcome)
        if earned:
            return abort(flow, status, why)
        return stage.hold(flow, status, why, unresolved=outcome)
    why, failure = worded(flow, outcome)
    if flow.volume is None:
        return stage.hold(flow, Status.REFUSED, why, failure=failure)
    return abort(flow, Status.REFUSED, why, failure=failure)
