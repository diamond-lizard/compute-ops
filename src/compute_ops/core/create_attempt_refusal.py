#!/usr/bin/env python3
# Persist a refusal the provider proved and, at most, continue its rate window.
"""Only the window this very rejection opened can continue, and only rechecked."""

from typing import TYPE_CHECKING

from compute_ops.core.create_attempt_types import RateWindow, Refused
from compute_ops.core.create_reply_shown import recorded
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.retry import retry_wait
from compute_ops.providers.base.provider_failures import FailureCause

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.creation_request import CreateRequest
    from compute_ops.core.state.rejections import RetryWindow
    from compute_ops.providers.base.provider_failures import ProviderFailure

# The optional delayed continuation boundary, owned by the caller: wait the rate
# policy where one applies, read a fresh provider account, satisfy the
# registration, quote and attachment prerequisite, then return the validated
# request, or None to decline.
type Recheck = Callable[[], CreateRequest | None]


def _resume(run: RentalRun, window: RetryWindow, request: CreateRequest | None) -> bool:
    """Record a fresh attempt for a rechecked request, or close the failed create.

    The guarded step checks the run's already verified account proof against
    the stored account and never contacts the provider; fresh provider evidence
    is the recheck's job. The stored quote must equal the rechecked one
    exactly; otherwise the failed create is finished.
    """
    at = run.clock()
    pair = None if request is None else (window, request)
    with run.step(at) as db:
        fresh = retry_wait(db, run.proof, window.attempt_id, pair, at)
    if fresh is None:
        return False
    run.attempt = fresh
    run.grant.arm(fresh.attempt_id)
    return True


def refuse(
    run: RentalRun,
    failure: ProviderFailure,
    recheck: Recheck | None,
    say: Callable[[], None],
) -> Refused | RateWindow | None:
    """Persist a proven refusal; None means a fresh rechecked attempt is armed.

    The rejection is durable before ``recheck`` runs, so an interruption inside
    it leaves the retry window open and nothing is resent. The fresh attempt is
    durable before its grant is armed. Without ``recheck`` a rate window stays
    durable and is only reported; no entry point here can continue it later.
    ``say`` tells the operator what the provider sent, once the rejection is durable.
    """
    limited = failure.cause is FailureCause.RATE_LIMIT
    reason = Rejection.RATE_LIMIT if limited else Rejection.REFUSED
    with recorded(say):
        at = run.clock()
        with run.step(at) as db:
            window = reject(db, run.proof, run.attempt.attempt_id, reason, at)
    if window is None:
        return Refused(failure)
    if recheck is None:
        return RateWindow(window, failure)
    return None if _resume(run, window, recheck()) else Refused(failure)
