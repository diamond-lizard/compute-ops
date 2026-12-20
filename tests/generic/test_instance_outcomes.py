#!/usr/bin/env python3
# Check a create that did not plainly succeed is rechecked once, with make pytest.
"""One exact match is adopted; anything else stays unclear and is never resent."""

from typing import TYPE_CHECKING

import pytest
from creation_support import EMPTY, MINE, SHAPE, listing, started, status_of
from fake_access import EchoTransport
from fake_client import scripted_client
from fake_transport import lost_connection, refused
from state_fixtures import viewed

from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.resources import Provenance
from compute_ops.providers.vast.instance_creation import create_labelled_instance
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError
from compute_ops.providers.vast.vast_errors import ApiStatusError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_an_unclear_outcome_adopts_what_the_attempt_actually_created(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    transport = EchoTransport([lost_connection(), listing(MINE)])
    with started(bound) as run:
        made = create_labelled_instance(scripted_client(transport), run, 77, SHAPE)
    assert made.target.identity.native_id == "4242"
    assert made.provenance is Provenance.RENTAL
    assert status_of(bound, made.attempt_id or "") is AttemptStatus.CONFIRMED


def test_a_refused_create_is_rechecked_and_never_marked_rejected(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    refusal = refused(400, "invalid_args", "bad shape")
    transport = EchoTransport([refusal, EMPTY])
    with started(bound) as run, pytest.raises(ApiStatusError):
        create_labelled_instance(scripted_client(transport), run, 77, SHAPE)
    assert [item.method for item in transport.requests] == ["PUT", "GET"]
    assert status_of(bound, run.attempt.attempt_id) is AttemptStatus.UNCLEAR


def test_a_refused_create_that_made_one_exact_instance_is_adopted(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    refusal = refused(500, "internal", "retry later")
    transport = EchoTransport([refusal, listing(MINE)])
    with started(bound) as run:
        made = create_labelled_instance(scripted_client(transport), run, 77, SHAPE)
    with viewed(bound.root) as db:
        assert recorded_all(db) == (made,)


def test_a_recheck_that_itself_fails_leaves_the_attempt_unclear(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    transport = EchoTransport([lost_connection() for _ in range(4)])
    with started(bound) as run, pytest.raises(AmbiguousOutcomeError):
        create_labelled_instance(scripted_client(transport), run, 77, SHAPE)
    assert len(transport.requests) == 4
    assert status_of(bound, run.attempt.attempt_id) is AttemptStatus.UNCLEAR
