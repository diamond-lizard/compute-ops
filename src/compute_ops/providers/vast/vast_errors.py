"""Errors raised when a call to vast.ai cannot be turned into an answer.

No error here ever carries the API key: any response text quoted in a message
has been through redaction first, and the key itself is never an argument to any
of them.
"""

from http import HTTPStatus

from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure

_STATUS_CAUSES: dict[int, FailureCause] = {
    HTTPStatus.UNAUTHORIZED: FailureCause.AUTH,
    HTTPStatus.PAYMENT_REQUIRED: FailureCause.INSUFFICIENT_FUNDS,
    HTTPStatus.FORBIDDEN: FailureCause.ACCESS_DENIED,
    HTTPStatus.TOO_MANY_REQUESTS: FailureCause.RATE_LIMIT,
}


def _status_cause(status: int) -> FailureCause:
    if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        return FailureCause.SERVER
    return _STATUS_CAUSES.get(status, FailureCause.OTHER)


class VastApiError(Exception):
    """Base class for every failure of a vast.ai call.

    ``new_contract`` is the one value kept from a refused or interrupted reply.
    """

    provider_failure = ProviderFailure(FailureCause.OTHER)
    new_contract: str | None = None


class MissingCredentialError(VastApiError):
    """Raised when a client would be built without an API key.

    Refused at construction rather than at the first call, so that the failure
    names the missing credential instead of arriving later as a confusing
    authentication error.
    """

    provider_failure = ProviderFailure(FailureCause.AUTH)

    def __init__(self) -> None:
        """Explain that a key is required and where it is meant to come from."""
        message = (
            "no vast.ai API key was supplied; it is read from `pass` at the "
            "entry named in your configuration"
        )
        super().__init__(message)


class ApiStatusError(VastApiError):
    """Raised when vast.ai answered, but refused the call.

    Carries the status and vast.ai's own error code so that a caller can tell
    one refusal from another --- an offer that has just been taken, say, from a
    key that lacks a permission --- without parsing the message.
    """

    error_code: str | None

    def __init__(
        self,
        description: str,
        status: int,
        error_code: str | None,
        detail: str,
    ) -> None:
        """Record what was attempted and how vast.ai refused it."""
        self.description = description
        self.status = status
        self.error_code = error_code
        self.detail = detail
        self.provider_failure = ProviderFailure(_status_cause(status))
        message = f"could not {description}: vast.ai answered {status}"
        super().__init__(f"{message}: {detail}" if detail else message)


class MalformedResponseError(VastApiError):
    """Raised when vast.ai answered with something this project cannot read.

    Kept distinct from a refusal, because it means the two sides disagree about
    the shape of the API rather than about whether a call was allowed.
    """

    provider_failure = ProviderFailure(FailureCause.UNREADABLE_RESPONSE)

    def __init__(self, description: str, reason: str) -> None:
        """Record what was attempted and what was wrong with the answer."""
        self.description = description
        self.reason = reason
        super().__init__(f"could not {description}: unreadable answer: {reason}")
