"""Recognising the failures that are worth simply trying again.

Three things go wrong temporarily rather than permanently: vast.ai asks for a
slower rate, vast.ai itself fails, or the call never completes at all. They are
told apart here because they are not equally informative for the person reading
the notice. None of them proves a creation call was rejected before it could
take effect, so none of them makes a creation call safe to repeat.
"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.vast.reply_text import shown_reply
from compute_ops.providers.vast.vast_responses import new_contract_in, parse_json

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
    new_contract: str | None = None
    shown: str | None = field(default=None, compare=False, repr=False)

    @property
    def provider_failure(self) -> ProviderFailure:
        """Classify the cause without claiming the endpoint rejected a dispatch."""
        return ProviderFailure(_CAUSES[self.reason], shown=self.shown)


_CAUSES = {
    TransientReason.RATE_LIMIT: FailureCause.RATE_LIMIT,
    TransientReason.SERVER_ERROR: FailureCause.SERVER,
    TransientReason.NETWORK: FailureCause.NETWORK,
}


def failure_in(response: HttpResponse) -> TransientFailure | None:
    """Return the transient failure a response represents, if it is one."""
    if response.status == RATE_LIMIT_STATUS:
        return TransientFailure(
            TransientReason.RATE_LIMIT,
            "vast.ai asked for a slower rate of calls",
            new_contract_in(parse_json(response.body)),
            shown_reply(response.status, response.body),
        )
    if response.status >= FIRST_SERVER_ERROR_STATUS:
        return TransientFailure(
            TransientReason.SERVER_ERROR,
            f"vast.ai answered {response.status}",
            new_contract_in(parse_json(response.body)),
            shown_reply(response.status, response.body),
        )
    return None
