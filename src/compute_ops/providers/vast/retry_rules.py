"""The rules deciding what happens after a transient failure.

Separated from the loop that applies them so that each rule can be read, and
tested, as the small decision it is: may this kind of call be repeated at all,
is there an attempt left to make, and how long should the wait be.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.base.provider_failures import is_retryable
from compute_ops.providers.vast.retry_errors import (
    CREATE_ADVICE,
    DESTROY_ADVICE,
    AmbiguousOutcomeError,
    TransientFailurePersistedError,
)

if TYPE_CHECKING:
    from compute_ops.core.config_schema import RetryConfig
    from compute_ops.providers.vast.transient import TransientFailure

BACKOFF_GROWTH = 2


def ensure_retryable(
    kind: CallKind,
    failure: TransientFailure,
    description: str,
) -> None:
    """Stop with an unclear outcome where this kind of call must not repeat."""
    if not is_retryable(kind, failure.provider_failure):
        advice = DESTROY_ADVICE if kind is CallKind.DESTROY else CREATE_ADVICE
        raise AmbiguousOutcomeError(description, failure, advice)


def ensure_attempts_remain(
    attempt: int,
    policy: RetryConfig,
    failure: TransientFailure,
    description: str,
) -> None:
    """Stop with a clear failure once the last permitted attempt is used up.

    Giving up and saying so is the point: waiting indefinitely on a service that
    keeps failing is indistinguishable, from outside, from having hung.
    """
    if attempt >= policy.max_attempts:
        raise TransientFailurePersistedError(description, attempt, failure)


def backoff_seconds(attempt: int, policy: RetryConfig) -> float:
    """Return the wait before the next attempt: growing, but firmly capped.

    The cap matters as much as the growth: doubling without one soon produces a
    wait far longer than an operator would ever sit through.
    """
    grown = policy.initial_backoff_seconds * BACKOFF_GROWTH ** (attempt - 1)
    return float(min(grown, policy.max_backoff_seconds))
