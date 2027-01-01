"""The one mechanism every vast.ai call recovers through.

Recovery lives here rather than in each call, so that there is a single place
where the rules are stated and a single place they can be changed.

What a given failure means depends on the kind of call that met it, which is why
the kind is an argument: the same lost connection is worth trying again on a
read, and is a genuinely unclear outcome on a creation.
"""

from typing import TYPE_CHECKING

from compute_ops.core.retry_reporting import RetryNotice
from compute_ops.providers.vast.http_types import (
    HttpRequest,
    HttpResponse,
    NetworkFailureError,
)
from compute_ops.providers.vast.reply_text import shown_unread
from compute_ops.providers.vast.retry_rules import (
    backoff_seconds,
    ensure_attempts_remain,
    ensure_retryable,
)
from compute_ops.providers.vast.transient import (
    TransientFailure,
    TransientReason,
    failure_in,
)

if TYPE_CHECKING:
    from compute_ops.core.retry_recovery import Recovery
    from compute_ops.providers.base.call_kinds import CallKind
    from compute_ops.providers.vast.http_transport import HttpTransport


def send_with_retries(
    transport: HttpTransport,
    request: HttpRequest,
    kind: CallKind,
    description: str,
    recovery: Recovery,
) -> HttpResponse:
    """Send one request, recovering from transient failures as its kind allows.

    Returns whatever answer finally arrived, including a refusal, which is the
    caller's business to interpret rather than something to try again. Raises
    when a creation call's outcome becomes unclear, or when attempts run out.
    """
    attempt = 1
    while True:
        outcome = attempt_send(transport, request)
        if isinstance(outcome, HttpResponse):
            return outcome
        ensure_retryable(kind, outcome, description)
        ensure_attempts_remain(attempt, recovery.policy, outcome, description)
        pause_before_retry(attempt, outcome, description, recovery)
        attempt += 1


def attempt_send(
    transport: HttpTransport,
    request: HttpRequest,
) -> HttpResponse | TransientFailure:
    """Make one attempt, returning either the answer or why there was none."""
    try:
        response = transport.send(request)
    except NetworkFailureError as error:
        shown = shown_unread(error.reason, error.text)
        return TransientFailure(TransientReason.NETWORK, error.reason, shown=shown)
    failure = failure_in(response)
    if failure is not None:
        return failure
    return response


def pause_before_retry(
    attempt: int,
    failure: TransientFailure,
    description: str,
    recovery: Recovery,
) -> None:
    """Announce the coming retry, then wait out its backoff.

    Announced before the wait rather than after it, so that a long wait is
    visibly a wait rather than a silence.
    """
    delay = backoff_seconds(attempt, recovery.policy)
    notice = RetryNotice(
        description=description,
        attempt=attempt,
        max_attempts=recovery.policy.max_attempts,
        delay_seconds=delay,
        reason=failure.reason,
        detail=failure.detail,
    )
    recovery.report(notice)
    recovery.sleep(delay)
