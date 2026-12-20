"""Replay decisions depend on both the operation and provider evidence."""

import pytest

from vast_engine.call_kinds import CallKind
from vast_engine.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
    is_retryable,
)


@pytest.mark.parametrize(
    ("kind", "cause", "rejection", "expected"),
    [
        (CallKind.READ, FailureCause.NETWORK, RejectionCertainty.UNKNOWN, True),
        (CallKind.READ, FailureCause.AUTH, RejectionCertainty.UNKNOWN, False),
        (CallKind.CREATE, FailureCause.RATE_LIMIT, RejectionCertainty.UNKNOWN, False),
        (
            CallKind.CREATE,
            FailureCause.RATE_LIMIT,
            RejectionCertainty.PROVEN_REJECTED,
            True,
        ),
        (
            CallKind.CREATE,
            FailureCause.SERVER,
            RejectionCertainty.PROVEN_REJECTED,
            False,
        ),
        (
            CallKind.CREATE,
            FailureCause.UNREADABLE_RESPONSE,
            RejectionCertainty.UNKNOWN,
            False,
        ),
        (
            CallKind.DESTROY,
            FailureCause.RATE_LIMIT,
            RejectionCertainty.PROVEN_REJECTED,
            False,
        ),
    ],
)
def test_retry_requires_operation_specific_evidence(
    kind: CallKind,
    cause: FailureCause,
    rejection: RejectionCertainty,
    *,
    expected: bool,
) -> None:
    assert is_retryable(kind, ProviderFailure(cause, rejection)) is expected
