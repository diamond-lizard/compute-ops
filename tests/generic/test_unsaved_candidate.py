#!/usr/bin/env python3
# Check that a candidate or instance that cannot be saved is named, with make pytest.
"""A candidate is never called created, and a committed record survives."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup, waiting
from unsaved_create_support import Clock, held, saved

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.unsaved_create import UnsavedCreateError, saving
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId

FACTS = ProviderFailure(FailureCause.UNREADABLE_RESPONSE, candidate_id="77")


def stored(bound: Bound, *failures: BaseException) -> tuple[str, str, str]:
    """Receive a damaged reply whose candidate cannot be stored at first."""
    clock = Clock()
    with held(bound, clock) as run:
        sent = run.attempt

        def send(_attempt: Attempt, /) -> ResourceId:
            clock.failures.extend(failures)
            raise ProviderCallError(FACTS, "scripted damaged reply")

        with pytest.raises((UnsavedCreateError, KeyboardInterrupt)) as caught:
            create_attempt(run, send, Lookup([]), waiting()[0])
    text = " ".join([str(caught.value), *getattr(caught.value, "__notes__", [])])
    return text, sent.label, sent.attempt_id


@pytest.mark.parametrize("failure", [OSError("disk full"), KeyboardInterrupt()])
def test_a_candidate_that_fails_to_store_is_named_and_retried(
    installed_bound: Bound, failure: BaseException
) -> None:
    text, label, attempt_id = stored(installed_bound, failure)
    assert "unproven candidate instance vast:77" in text
    assert label in text
    assert "created" not in text
    assert "could not be confirmed" not in text
    assert saved(installed_bound, attempt_id).candidate_id == "77"


def test_an_unrecorded_candidate_is_said_to_be_so(installed_bound: Bound) -> None:
    failures = (OSError("first"), OSError("second"))
    text, _, attempt_id = stored(installed_bound, *failures)
    assert "could not be confirmed as recorded" in text
    assert saved(installed_bound, attempt_id).candidate_id is None


def _interrupted_after_commit(run: RentalRun) -> None:
    with saving(run, run.attempt, "31"):
        run.confirm("31")
        raise KeyboardInterrupt


def test_an_interrupt_after_the_commit_keeps_the_confirmed_record(
    installed_bound: Bound,
) -> None:
    with held(installed_bound, Clock()) as run:
        attempt_id = run.attempt.attempt_id
        with pytest.raises(KeyboardInterrupt) as caught:
            _interrupted_after_commit(run)
    after = saved(installed_bound, attempt_id)
    assert (after.status, after.result_id) == (AttemptStatus.CONFIRMED, "31")
    notes = " ".join(caught.value.__notes__)
    assert "vast:31" in notes
    assert "could not be confirmed" not in notes
