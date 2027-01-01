#!/usr/bin/env python3
# Check a create attempt prints what the provider said once its outcome is durable.
"""The print precedes the recheck or the lookup wait, and follows the record."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, prepared
from create_attempt_support import OK, Lookup, Sender, waiting
from creation_support import started, status_of

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.resources import Target
from compute_ops.core.unidentified_reply import Unidentified
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.state.creation_request import CreateRequest
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult

UNKNOWN, PROVEN = RejectionCertainty.UNKNOWN, RejectionCertainty.PROVEN_REJECTED


def refusing(
    text: str, cause: FailureCause, kind: RejectionCertainty
) -> ProviderCallError:
    """Build the failure an adapter raises, with its display-only text."""
    facts = ProviderFailure(cause, kind, shown=text)
    return ProviderCallError(facts, "scripted")


def test_each_rechecked_rate_rejection_prints_before_the_recheck(
    installed_bound: Bound,
) -> None:
    said: list[str] = []
    sender = Sender([refusing("S-429", FailureCause.RATE_LIMIT, PROVEN), OK])

    def recheck() -> CreateRequest:
        assert said == ["S-429"]
        return prepared(INSTANCE)

    with started(installed_bound) as run:
        outcome = create_attempt(
            run, sender, Lookup([]), waiting()[0], recheck, said.append
        )
    assert isinstance(outcome, Created)
    assert said == ["S-429"]


@pytest.mark.parametrize("lost", [True, False], ids=["failure", "no-id"])
def test_an_unclear_create_prints_once_it_is_durable_and_before_the_lookup(
    installed_bound: Bound, *, lost: bool
) -> None:
    heard: list[tuple[str, AttemptStatus, int]] = []
    failure = refusing("S-LOST", FailureCause.NETWORK, UNKNOWN)
    sender = Sender([failure if lost else Unidentified("S-LOST")])
    with started(installed_bound) as run:
        attempt = run.attempt.attempt_id

        def say(text: str) -> None:
            heard.append((text, status_of(installed_bound, attempt), len(reads)))

        def look(kind: ResourceKind, label: str) -> LookupResult[Target]:
            reads.append(label)
            return ExactMatch(Target(ResourceId("vast", "31"), kind, label))

        reads: list[str] = []
        outcome = create_attempt(run, sender, Lookup([look]), waiting()[0], None, say)
    assert isinstance(outcome, Created)
    assert heard == [("S-LOST", AttemptStatus.UNCLEAR, 0)]
