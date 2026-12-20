"""Recognising the failures that are worth simply trying again.

Three things go wrong temporarily rather than permanently: vast.ai asks for a
slower rate, vast.ai itself fails, or the call never completes at all. They are
told apart here because they are not equally informative for the person reading
the notice. None of them proves a creation call was rejected before it could
take effect, so none of them makes a creation call safe to repeat.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpResponse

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


def is_retryable(kind: CallKind) -> bool:
    """Return whether a call of this kind may be repeated after a transient failure.

    Only a read is repeated. A creation call is never repeated, whatever the
    failure: a status code alone does not prove nothing was created, and a
    resent create would bypass the recorded dispatch and its limit. A
    destruction is not repeated here either, because every send of one must
    first be charged against its recorded budget; its caller decides, after
    looking the target up, whether another charged try is warranted.
    """
    return kind is CallKind.READ
