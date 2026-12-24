#!/usr/bin/env python3
# Run one live create attempt without ever resending an unclear dispatch.
"""Callable by the future rent coordinator; it owns no storage and no provider."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.create_attempt_lookup import require_bounds, wait_for_original
from compute_ops.core.create_attempt_refusal import refuse
from compute_ops.core.create_attempt_send import send_once
from compute_ops.core.create_attempt_types import Created, Unresolved
from compute_ops.core.state.resources import Target
from compute_ops.core.unsaved_create import saving
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import (
    ProviderFailure,
    RejectionCertainty,
)

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_refusal import Recheck
    from compute_ops.core.create_attempt_types import CreateOutcome, CreateSend
    from compute_ops.core.original_observation import AttemptLookup
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting


def _save(run: RentalRun, native_id: str, *, looked_up: bool) -> Resource:
    with saving(run, run.attempt, native_id):
        return run.confirm(native_id, looked_up=looked_up)


def _mark_unclear(run: RentalRun, candidate: str | None) -> None:
    """Keep the charge; a failure to keep a candidate still names it."""
    if candidate is None:
        run.unclear()
        return
    with saving(run, run.attempt, candidate, "unproven candidate"):
        run.unclear(candidate)


def _after_unclear(
    run: RentalRun,
    lookup: AttemptLookup,
    waiting: Waiting,
    failure: ProviderFailure | None,
) -> CreateOutcome:
    """Keep the charge and candidate durable, then wait for the original only."""
    candidate = None if failure is None else failure.candidate_id
    _mark_unclear(run, candidate)
    attempt = replace(run.attempt, candidate_id=candidate)
    found = wait_for_original(attempt, lookup, waiting)
    if isinstance(found, Target):
        saved = _save(run, found.identity.native_id, looked_up=True)
        return Created(saved, by_lookup=True)
    gone = failure is not None and failure.offer_gone
    return Unresolved(found, attempt.attempt_id, offer_gone=gone)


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
        return Created(_save(run, sent.native_id, looked_up=False), by_lookup=False)
    proven = RejectionCertainty.PROVEN_REJECTED
    failure = sent if isinstance(sent, ProviderFailure) else None
    if failure is not None and failure.rejection is proven:
        return refuse(run, failure, recheck)
    return _after_unclear(run, lookup, waiting, failure)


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
