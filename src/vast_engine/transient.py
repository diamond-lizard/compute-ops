"""Recognising the failures that are worth simply trying again.

Three things go wrong temporarily rather than permanently: vast.ai asks for a
slower rate, vast.ai itself fails, or the call never completes at all. They are
told apart here because they are not equally informative --- only a rate limit
proves a call was rejected before it could take effect, which is what makes it
the one transient failure a creation call may safely repeat.
"""

from dataclasses import dataclass
from enum import StrEnum

from vast_engine.call_kinds import CallKind
from vast_engine.http_types import HttpResponse

RATE_LIMIT_STATUS = 429
FIRST_SERVER_ERROR_STATUS = 500


class TransientReason(StrEnum):
    """Why a call is worth trying again."""

    RATE_LIMIT = "rate limit"
    SERVER_ERROR = "server error"
    NETWORK = "network failure"


@dataclass(frozen=True)
class TransientFailure:
    """One transient failure, in terms an operator can be told about."""

    reason: TransientReason
    detail: str


def failure_in(response: HttpResponse) -> TransientFailure | None:
    """Return the transient failure a response represents, if it is one."""
    if response.status == RATE_LIMIT_STATUS:
        return TransientFailure(
            TransientReason.RATE_LIMIT,
            "vast.ai asked for a slower rate of calls",
        )
    if response.status >= FIRST_SERVER_ERROR_STATUS:
        return TransientFailure(
            TransientReason.SERVER_ERROR,
            f"vast.ai answered {response.status}",
        )
    return None


def is_retryable(kind: CallKind, reason: TransientReason) -> bool:
    """Return whether a call of this kind may be repeated after this failure.

    A creation call may only be repeated after a rate limit, because that alone
    proves nothing was created. Anything else leaves open the possibility that
    a resource now exists and is being paid for, unseen.
    """
    if kind is CallKind.CREATE:
        return reason is TransientReason.RATE_LIMIT
    return True
