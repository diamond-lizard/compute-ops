"""Tests for creating a volume carefully, and admitting what cannot be told."""

import json
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from creation_support import started, status_of
from fake_access import LABEL, EchoTransport
from fake_client import scripted_client
from fake_transport import Answer, lost_connection, ok
from state_fixtures import viewed

from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.resources import Provenance
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.volume_creation import (
    UnidentifiedVolumeError,
    create_labelled_volume,
)

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

MADE = ok('{"success": true, "volume_name": "V.1"}')
NAMED = {"id": 7, "machine_id": 20, "name": LABEL}


def listed(*volumes: dict[str, object]) -> Answer:
    """Return a volume listing."""
    return ok(json.dumps({"volumes": list(volumes)}))


def test_a_volume_is_created_under_its_attempt_label_and_confirmed(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    transport = EchoTransport([MADE, listed(NAMED)])
    with started(bound, FRESH) as run:
        made = create_labelled_volume(scripted_client(transport), run, 333, 128)
        label = run.attempt.label
    sent = json.loads(transport.requests[0].body or b"{}")
    assert sent == {"id": 333, "size": 128, "name": label}
    assert made.provenance is Provenance.RENTAL
    assert made.target.identity.native_id == "7"
    assert status_of(bound, made.attempt_id or "") is AttemptStatus.CONFIRMED


def test_a_volume_whose_identifier_cannot_be_told_is_left_unclear(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    transport = EchoTransport([MADE, listed()])
    with (
        started(bound, FRESH) as run,
        pytest.raises(UnidentifiedVolumeError, match="cannot tell which"),
    ):
        create_labelled_volume(scripted_client(transport), run, 333, 128)
    assert [item.method for item in transport.requests] == ["PUT", "GET"]
    assert status_of(bound, run.attempt.attempt_id) is AttemptStatus.UNCLEAR
    with viewed(bound.root) as db:
        assert recorded_all(db) == ()


def test_a_lost_create_is_adopted_only_by_one_exact_label(
    installed_bound: Bound,
) -> None:
    transport = EchoTransport([lost_connection(), listed(NAMED)])
    with started(installed_bound, FRESH) as run:
        made = create_labelled_volume(scripted_client(transport), run, 333, 128)
    assert made.target.identity.native_id == "7"


@pytest.mark.parametrize(
    "found",
    [
        listed(NAMED, {"id": 8, "machine_id": 20, "name": LABEL}),
        listed(NAMED, {"id": 8, "machine_id": 20}),
    ],
)
def test_a_lost_create_with_an_unreliable_listing_stays_unclear(
    installed_bound: Bound, found: Answer
) -> None:
    bound = installed_bound
    transport = EchoTransport([lost_connection(), found])
    with (
        started(bound, FRESH) as run,
        pytest.raises(VastApiError),
    ):
        create_labelled_volume(scripted_client(transport), run, 333, 128)
    assert status_of(bound, run.attempt.attempt_id) is AttemptStatus.UNCLEAR
    with viewed(bound.root) as db:
        assert recorded_all(db) == ()
