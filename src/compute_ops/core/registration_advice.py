#!/usr/bin/env python3
# Word the advice given when SSH key registration cannot be read.
"""A registration that could not be read is not a key that is missing."""

from types import MappingProxyType

from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.provider_outcomes import ProviderCallError

_RETRY = "the request failed; retry {command}"
_ACCESS = "check the API key and its permissions, then rerun {command}"
_UNREADABLE = (
    "the provider's reply could not be used to check the key; rerun {command}, "
    "and if this repeats, confirm the key in the provider's console"
)
_OTHER = (
    "the cause was {cause}; rerun {command} "
    "and confirm that the key is listed in the provider's console"
)
_ADVICE = MappingProxyType(
    {
        FailureCause.RATE_LIMIT: _RETRY,
        FailureCause.SERVER: _RETRY,
        FailureCause.NETWORK: _RETRY,
        FailureCause.AUTH: _ACCESS,
        FailureCause.ACCESS_DENIED: _ACCESS,
        FailureCause.UNREADABLE_RESPONSE: _UNREADABLE,
    }
)


def unverified(error: ProviderCallError | ValueError, command: str) -> str:
    """Say why no comparison was made and how to check again.

    A ``ValueError`` means a listed key could not be parsed.
    """
    cause = (
        error.failure.cause
        if isinstance(error, ProviderCallError)
        else FailureCause.UNREADABLE_RESPONSE
    )
    advice = _ADVICE.get(cause, _OTHER).format(cause=cause.value, command=command)
    return (
        "registration could not be verified, "
        f"which does not mean the key is missing: {advice}"
    )
