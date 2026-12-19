#!/usr/bin/env python3
# Check nothing is resent or adopted unless exactly one label matches, with make pytest.
"""An unclear creation keeps its charge and blocks any further rental."""

from typing import TYPE_CHECKING

import pytest
from creation_support import EMPTY, MINE, SHAPE, again, listing, started, status_of
from fake_access import EchoTransport
from fake_client import scripted_client
from fake_transport import Answer, lost_connection, rate_limited, server_error
from operation_support import busy
from state_fixtures import viewed

from vast_engine.instance_creation import create_labelled_instance
from vast_engine.retry_errors import AmbiguousOutcomeError
from vast_engine.state.attempts import AttemptStatus
from vast_engine.state.resource_inventory import recorded_all
from vast_engine.state.schema import StateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


@pytest.mark.parametrize(
    "failure",
    [lost_connection(), server_error(), rate_limited()],
)
def test_no_failure_is_ever_resent_and_none_found_stays_unclear(
    installed_bound: Bound, failure: Answer
) -> None:
    bound = installed_bound
    transport = EchoTransport([failure, EMPTY])
    with started(bound) as run, pytest.raises(AmbiguousOutcomeError):
        create_labelled_instance(scripted_client(transport), run, 77, SHAPE)
    assert [item.method for item in transport.requests] == ["PUT", "GET"]
    assert status_of(bound, run.attempt.attempt_id) is AttemptStatus.UNCLEAR
    assert not busy(bound.root, run.attempt.op_id)
    with viewed(bound.root) as db:
        assert recorded_all(db) == ()
    with pytest.raises(StateError, match="Resolve outstanding"), again(bound):
        pytest.fail("a rental must not start beside an unclear creation")


@pytest.mark.parametrize(
    "found",
    [
        listing(MINE, {"id": 5, "label": MINE["label"]}),
        listing(MINE, {"id": 5}),
        listing({"id": 5, "label": "other"}),
    ],
)
def test_several_partly_named_or_other_matches_are_never_adopted(
    installed_bound: Bound, found: Answer
) -> None:
    bound = installed_bound
    transport = EchoTransport([lost_connection(), found])
    with started(bound) as run, pytest.raises(AmbiguousOutcomeError):
        create_labelled_instance(scripted_client(transport), run, 77, SHAPE)
    assert status_of(bound, run.attempt.attempt_id) is AttemptStatus.UNCLEAR
    with viewed(bound.root) as db:
        assert recorded_all(db) == ()
