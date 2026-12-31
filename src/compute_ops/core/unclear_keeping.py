#!/usr/bin/env python3
# Imported by the live create attempt: make it unclear before anything is looked up.
"""The charge and any unproven ID are durable before the first listing read."""

from typing import TYPE_CHECKING

from compute_ops.core.create_attempt_send import stored
from compute_ops.core.create_attempt_types import Claimed
from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.volume_findings import store_named_id
from compute_ops.core.unsaved_create import saving

if TYPE_CHECKING:
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.provider_failures import ProviderFailure


def _keep_named(run: RentalRun, native_id: str) -> Attempt:
    """Make the attempt unclear and keep the ID its reply named, in one write."""
    with saving(run, run.attempt, native_id, "unproven named", named=True):
        at, attempt_id = run.clock(), run.attempt.attempt_id
        with run.step(at) as db:
            mark_unclear(db, run.proof, attempt_id, at)
            store_named_id(db, attempt_id, native_id)
    return stored(run)


def keep_unclear(run: RentalRun, sent: ProviderFailure | Claimed | None) -> Attempt:
    """Keep the charge and any unproven ID; give the attempt as now stored.

    A failure to keep a candidate or a named ID still names it.
    """
    if isinstance(sent, Claimed):
        return _keep_named(run, sent.native_id)
    candidate = None if sent is None else sent.candidate_id
    if candidate is None:
        run.unclear()
        return run.attempt
    with saving(run, run.attempt, candidate, "unproven candidate"):
        run.unclear(candidate)
    return stored(run)
