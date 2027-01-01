#!/usr/bin/env python3
# Run one live create attempt without ever resending an unclear dispatch.
"""Callable by the future rent coordinator; it owns no storage and no provider."""

from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.create_attempt_lookup import require_bounds, wait_for_original
from compute_ops.core.create_attempt_refusal import refuse
from compute_ops.core.create_attempt_send import send_once
from compute_ops.core.create_attempt_types import Claimed, Created, Unresolved
from compute_ops.core.create_reply_shown import quiet, recorded, show_reply
from compute_ops.core.original_observation import observe_original
from compute_ops.core.state.resources import Target
from compute_ops.core.unclear_keeping import keep_unclear
from compute_ops.core.unsaved_create import saving
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import (
    ProviderFailure,
    RejectionCertainty,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.create_attempt_refusal import Recheck
    from compute_ops.core.create_attempt_types import CreateOutcome, CreateSend
    from compute_ops.core.original_observation import AttemptLookup
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting


def _save(run: RentalRun, native_id: str, *, looked_up: bool) -> Resource:
    with saving(run, run.attempt, native_id):
        return run.confirm(native_id, looked_up=looked_up)


def _after_unclear(
    run: RentalRun,
    lookup: AttemptLookup,
    waiting: Waiting,
    sent: ProviderFailure | Claimed | None,
    say: Callable[[], None],
) -> CreateOutcome:
    """Keep the charge and unproven ID durable, say why, then wait for the original."""
    with recorded(say):
        attempt = keep_unclear(run, sent)
    look = partial(observe_original, run.owner.root, attempt, lookup)
    found = wait_for_original(attempt.label, look, waiting)
    if isinstance(found, Target):
        saved = _save(run, found.identity.native_id, looked_up=True)
        return Created(saved, by_lookup=True)
    gone = isinstance(sent, ProviderFailure) and sent.offer_gone
    return Unresolved(found, attempt.attempt_id, offer_gone=gone)


def _once(  # noqa: PLR0913, PLR0917
    run: RentalRun,
    send: CreateSend,
    lookup: AttemptLookup,
    waiting: Waiting,
    recheck: Recheck | None,
    warn: Callable[[str], None],
) -> CreateOutcome | None:
    """Spend the grant and settle on what the reply proved; None means continue."""
    provider, sent = run.attempt.provider, send_once(run, send)
    if isinstance(sent, ResourceId) and sent.provider == provider:
        return Created(_save(run, sent.native_id, looked_up=False), by_lookup=False)
    say = partial(show_reply, warn, sent)
    proven = RejectionCertainty.PROVEN_REJECTED
    if isinstance(sent, ProviderFailure) and sent.rejection is proven:
        return refuse(run, sent, recheck, say)
    kept = sent if isinstance(sent, ProviderFailure | Claimed) else None
    return _after_unclear(run, lookup, waiting, kept, say)


def create_attempt(  # noqa: PLR0913, PLR0917
    run: RentalRun,
    send: CreateSend,
    lookup: AttemptLookup,
    waiting: Waiting,
    recheck: Recheck | None = None,
    warn: Callable[[str], None] = quiet,
) -> CreateOutcome:
    """Send the run's armed attempt once and report its settled outcome.

    Only a proven rate rejection can continue, and only when ``recheck`` returns
    a validated request; else the window goes to the caller. An unclear send is
    looked up by label and never sent again. What the provider said of a create
    that did not succeed goes to ``warn`` once the outcome is durable, before the
    recheck or the lookup wait; an interrupt there leaves that outcome recorded.
    """
    require_bounds(waiting)
    while (outcome := _once(run, send, lookup, waiting, recheck, warn)) is None:
        pass
    return outcome
