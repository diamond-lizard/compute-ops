#!/usr/bin/env python3
# Run one live create attempt without ever resending an unclear dispatch.
"""Callable by the future rent coordinator; it owns no storage and no provider."""

from typing import TYPE_CHECKING

from compute_ops.core.create_attempt_lookup import require_bounds, wait_for_original
from compute_ops.core.create_attempt_refusal import refuse
from compute_ops.core.create_attempt_send import send_once
from compute_ops.core.create_attempt_types import Created, Unresolved
from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import (
    ProviderFailure,
    RejectionCertainty,
)

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_refusal import Recheck
    from compute_ops.core.create_attempt_types import (
        AttemptLookup,
        CreateOutcome,
        CreateSend,
    )
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.waiting import Waiting


def _after_unclear(
    run: RentalRun, lookup: AttemptLookup, waiting: Waiting
) -> CreateOutcome:
    """Keep the possible charge durable, then wait for the original label only."""
    run.unclear()
    found = wait_for_original(run.attempt, lookup, waiting)
    if isinstance(found, Target):
        return Created(run.confirm(found.identity.native_id), by_lookup=True)
    return Unresolved(found, run.attempt.attempt_id)


def _once(
    run: RentalRun,
    send: CreateSend,
    lookup: AttemptLookup,
    waiting: Waiting,
    recheck: Recheck | None,
) -> CreateOutcome | None:
    """Spend the grant and settle on what the reply proved; None means continue."""
    provider = run.attempt.provider
    sent = send_once(run, send)
    if isinstance(sent, ResourceId) and sent.provider == provider:
        return Created(run.confirm(sent.native_id), by_lookup=False)
    proven = RejectionCertainty.PROVEN_REJECTED
    if isinstance(sent, ProviderFailure) and sent.rejection is proven:
        return refuse(run, sent, recheck)
    return _after_unclear(run, lookup, waiting)


def create_attempt(
    run: RentalRun,
    send: CreateSend,
    lookup: AttemptLookup,
    waiting: Waiting,
    recheck: Recheck | None = None,
) -> CreateOutcome:
    """Send the run's armed attempt once and report its settled outcome.

    Only a proven rate rejection can continue, and only when ``recheck`` returns
    a freshly validated request; otherwise the window goes to the caller. An
    unclear send is looked up by label and never sent again.
    """
    require_bounds(waiting)
    while (outcome := _once(run, send, lookup, waiting, recheck)) is None:
        pass
    return outcome
