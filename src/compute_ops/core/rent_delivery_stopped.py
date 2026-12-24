#!/usr/bin/env python3
# Settle a delivery whose create did not produce a resource.
"""An unresolved or refused create is held, or what preceded it is cleaned up."""

from typing import TYPE_CHECKING

from compute_ops.core import rent_delivery_reasons as said
from compute_ops.core import rent_delivery_stages as stage
from compute_ops.core.create_attempt_types import Unresolved
from compute_ops.core.rent_delivery_failure import abort
from compute_ops.core.rent_delivery_types import Status
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import RateWindow, Refused
    from compute_ops.core.rent_delivery_types import Delivery
    from compute_ops.core.rent_dispatch import Flow


def stopped(
    flow: Flow, outcome: Unresolved | Refused | RateWindow, kind: ResourceKind
) -> Delivery:
    """Report a create that did not succeed, cleaning up whatever came before."""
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
