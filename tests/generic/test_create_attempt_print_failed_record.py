#!/usr/bin/env python3
# Check the reply is still printed when recording the create's outcome fails.
"""The recording's own error is the one raised, after the reply was shown."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup, waiting
from unsaved_create_support import Clock, held

from compute_ops.core.create_attempt import create_attempt
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.create_attempt_types import SendReply
    from compute_ops.core.state.attempts import Attempt


@pytest.mark.parametrize(
    ("cause", "kind"),
    [
        (FailureCause.NETWORK, RejectionCertainty.UNKNOWN),
        (FailureCause.RATE_LIMIT, RejectionCertainty.PROVEN_REJECTED),
    ],
    ids=["unclear", "proven-rejection"],
)
def test_a_failed_record_still_shows_the_reply_and_raises_its_own_error(
    installed_bound: Bound, cause: FailureCause, kind: RejectionCertainty
) -> None:
    said: list[str] = []
    clock = Clock()
    failure = ProviderCallError(ProviderFailure(cause, kind, shown="S"), "scripted")

    def send(_attempt: Attempt, /) -> SendReply:
        clock.failures.append(OSError("disk full"))
        raise failure

    with held(installed_bound, clock) as run, pytest.raises(OSError, match="disk"):
        create_attempt(run, send, Lookup([]), waiting()[0], None, said.append)
    assert said == ["S"]
