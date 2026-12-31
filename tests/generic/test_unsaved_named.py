#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_unsaved_named.py
"""A volume ID named by a create reply is named in the result when saving it fails."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup, waiting
from unsaved_create_support import Clock, held, saved

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Claimed
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.unproven_ids import unproven_id
from compute_ops.core.unsaved_create import UnsavedCreateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt


def stored(bound: Bound, *failures: BaseException) -> tuple[str, str, str]:
    """Receive a reply naming volume 55 whose save fails at the named-ID write."""
    clock = Clock()
    with held(bound, clock, volume=True) as run:
        sent = run.attempt

        def send(_attempt: Attempt, /) -> Claimed:
            clock.failures.extend(failures)
            return Claimed("55")

        with pytest.raises((UnsavedCreateError, KeyboardInterrupt)) as caught:
            create_attempt(run, send, Lookup([]), waiting()[0])
    text = " ".join([str(caught.value), *getattr(caught.value, "__notes__", [])])
    return text, sent.label, sent.attempt_id


@pytest.mark.parametrize("failure", [OSError("disk full"), KeyboardInterrupt()])
def test_a_named_id_that_fails_to_save_is_named_and_kept(
    installed_bound: Bound, failure: BaseException
) -> None:
    text, label, attempt_id = stored(installed_bound, failure)
    assert "unproven named volume vast:55" in text
    assert label in text
    assert "created" not in text
    assert "could not be confirmed" not in text
    after = saved(installed_bound, attempt_id)
    assert (after.status, unproven_id(after)) == (AttemptStatus.UNCLEAR, "55")


def test_an_unrecorded_named_id_is_said_to_be_so(installed_bound: Bound) -> None:
    failures = (OSError("first"), OSError("second"))
    text, _, attempt_id = stored(installed_bound, *failures)
    assert "vast:55" in text
    assert "could not be confirmed as recorded" in text
    assert unproven_id(saved(installed_bound, attempt_id)) is None
