#!/usr/bin/env python3
# Check an interrupt while the provider's reply is printed loses no recorded outcome.
"""The outcome and any candidate ID are durable before the print, so they stay."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import OK, Lookup, Sender, waiting
from creation_support import started, status_of
from unsaved_create_support import saved as stored

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


class Interrupted(BaseException):
    """Raised by the printer, as a Ctrl-C during the write would be."""


def say(_text: str) -> None:
    """Print nothing; be interrupted instead."""
    raise Interrupted


def refusing(
    cause: FailureCause, kind: RejectionCertainty, candidate: str | None
) -> Exception:
    """Build the failure an adapter raises, with display text and maybe a candidate."""
    facts = ProviderFailure(cause, kind, candidate_id=candidate, shown="S")
    return ProviderCallError(facts, "scripted")


def test_an_interrupt_in_the_print_keeps_the_unclear_attempt_and_its_candidate(
    installed_bound: Bound,
) -> None:
    lookup = Lookup([])
    damaged = refusing(
        FailureCause.UNREADABLE_RESPONSE, RejectionCertainty.UNKNOWN, "77"
    )
    sender = Sender([damaged])
    with started(installed_bound) as run:
        with pytest.raises(Interrupted):
            create_attempt(run, sender, lookup, waiting()[0], None, say)
        kept = stored(installed_bound, run.attempt.attempt_id)
    assert (kept.status, kept.candidate_id) == (AttemptStatus.UNCLEAR, "77")
    assert lookup.calls == []
    assert len(sender.attempts) == 1


def test_an_interrupt_in_the_print_keeps_a_proven_rejection_durable(
    installed_bound: Bound,
) -> None:
    limited = refusing(
        FailureCause.RATE_LIMIT, RejectionCertainty.PROVEN_REJECTED, None
    )
    sender = Sender([limited, OK])
    with started(installed_bound) as run:
        with pytest.raises(Interrupted):
            create_attempt(run, sender, Lookup([]), waiting()[0], None, say)
        status = status_of(installed_bound, run.attempt.attempt_id)
    assert status is AttemptStatus.ABANDONED
    assert len(sender.attempts) == 1
