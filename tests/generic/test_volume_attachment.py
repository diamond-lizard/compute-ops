"""Tests for when a volume is made, and which one an instance comes up with."""

import json
from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_rental import CREATED, offer_answer, request
from fake_terminal import FakeTerminal
from fake_transport import ScriptedTransport, ok

from vast_engine.confirmation import Confirmation
from vast_engine.rent import RentalDeclinedError, rent_named_offer
from vast_engine.state_records import VolumeRecord
from vast_engine.volume_plan import VolumeIntent, VolumePlan


def test_the_volume_is_only_made_once_the_operator_has_agreed(
    tmp_path: Path,
) -> None:
    made: list[int] = []

    def provision() -> int:
        made.append(99)
        return 99

    transport = ScriptedTransport([ok(offer_answer())])
    plan = VolumePlan(VolumeIntent.CREATE_VOLUME)
    rented = request(volume_plan=plan, mount_path="/volume", provision_volume=provision)
    declined = Confirmation(ask=lambda _: "no", input_stream=FakeTerminal())
    with pytest.raises(RentalDeclinedError):
        rent_named_offer(scripted_client(transport), tmp_path, rented, declined)
    assert made == []


def test_an_existing_volume_is_attached_rather_than_another_being_made(
    tmp_path: Path,
) -> None:
    transport = ScriptedTransport([ok(offer_answer()), ok(CREATED)])
    existing = VolumePlan(
        VolumeIntent.REUSE,
        existing_volume_id=9,
        existing_machine_id=20,
    )
    rent_named_offer(
        scripted_client(transport),
        tmp_path,
        request(volume_plan=existing, mount_path="/volume"),
        Confirmation(given_in_advance=True),
    )
    sent = json.loads(transport.requests[1].body or b"{}")
    assert sent["volume_info"]["volume_id"] == 9


def test_a_rental_with_no_cache_comes_up_without_a_volume(
    tmp_path: Path,
) -> None:
    transport = ScriptedTransport([ok(offer_answer()), ok(CREATED)])
    rent_named_offer(
        scripted_client(transport),
        tmp_path,
        request(),
        Confirmation(given_in_advance=True),
    )
    sent = json.loads(transport.requests[1].body or b"{}")
    assert "volume_info" not in sent


def test_a_volume_record_says_which_machine_it_can_never_leave() -> None:
    record = VolumeRecord("abc", "speakjump_ops_abc", 333, 0.0, 20, 9)
    assert record.machine_id == 20
