"""Tests for creating a volume and attaching it to the rented instance."""

import json
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from creation_support import started
from fake_access import EchoTransport
from fake_client import scripted_client
from fake_rental import CAPACITY, LISTED, MADE, ROOM, VOLUME, room_answer
from fake_transport import ok

from compute_ops.core.instance_shape import VolumeAttachment, build_instance_shape
from compute_ops.core.state.terms import Quote
from compute_ops.providers.vast import volume_provisioning as capacity
from compute_ops.providers.vast.volume_capacity import StorageRateMissingError
from compute_ops.providers.vast.volume_creation import create_labelled_volume
from compute_ops.providers.vast.volume_rates import VolumeRateChangedError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

PRICELESS = '{"offers": [{"id": 333, "machine_id": 20, "disk_space": 4096.0}]}'


def test_capacity_is_looked_for_on_the_machine_about_to_be_rented_on() -> None:
    transport = EchoTransport([ok(CAPACITY)])
    assert capacity.capacity_offer(scripted_client(transport), 20, VOLUME) == 333
    asked = json.loads(transport.requests[0].body or b"{}")
    assert asked == {"machine_id": {"eq": 20}, "allocated_storage": 128}


def test_capacity_other_than_the_quoted_one_is_refused_before_anything_is_made() -> (
    None
):
    transport = EchoTransport([ok(CAPACITY)])
    other = Quote("334", "USD", VOLUME.terms)
    with pytest.raises(capacity.CapacityChangedError, match="333"):
        capacity.capacity_offer(scripted_client(transport), 20, other)
    assert len(transport.requests) == 1


@pytest.mark.parametrize(
    ("changed", "what"),
    [
        ({"storage_cost": 0.06}, "monthly unit rate was accepted as 0.045"),
        ({"storage_total_cost": 0.0099}, "quoted hourly equivalent was accepted"),
    ],
)
def test_capacity_whose_rate_changed_is_refused_before_the_volume_is_made(
    changed: dict[str, float], what: str
) -> None:
    transport = EchoTransport([ok(room_answer(**changed))])
    with pytest.raises(VolumeRateChangedError, match=what):
        capacity.capacity_offer(scripted_client(transport), 20, VOLUME)
    assert [item.method for item in transport.requests] == ["POST"]


def test_capacity_without_its_quoted_hourly_equivalent_is_refused() -> None:
    absent = {key: value for key, value in ROOM.items() if key != "storage_total_cost"}
    transport = EchoTransport([ok(json.dumps({"offers": [absent]}))])
    with pytest.raises(StorageRateMissingError, match="publishes no storage rate"):
        capacity.capacity_offer(scripted_client(transport), 20, VOLUME)


def test_capacity_publishing_no_storage_rate_is_refused_not_priced_at_zero() -> None:
    transport = EchoTransport([ok(PRICELESS)])
    with pytest.raises(StorageRateMissingError, match="publishes no storage rate"):
        capacity.capacity_offer(scripted_client(transport), 20, VOLUME)


def test_a_volume_is_created_in_its_own_right_so_it_can_carry_a_label(
    installed_bound: Bound,
) -> None:
    transport = EchoTransport([ok(CAPACITY), ok(MADE), ok(LISTED)])
    client = scripted_client(transport)
    with started(installed_bound, FRESH) as run:
        offer = capacity.capacity_offer(client, 20, VOLUME)
        create_labelled_volume(client, run, offer, 128)
    made = json.loads(transport.requests[1].body or b"{}")
    assert made == {"id": 333, "size": 128, "name": run.attempt.label}


def test_an_instance_comes_up_with_a_volume_that_already_exists() -> None:
    attachment = VolumeAttachment(mount_path="/volume", volume_id=99)
    shape = build_instance_shape("ubuntu:22.04", 64, "test_label", attachment)
    assert shape["volume_info"] == {
        "create_new": False,
        "volume_id": 99,
        "mount_path": "/volume",
    }


def test_an_instance_disables_the_auto_tmux_wrapper_at_first_boot() -> None:
    shape = build_instance_shape("python:3.13.7-slim-bookworm", 64, "test_label")
    assert shape["onstart"] == "touch /root/.no_auto_tmux"
