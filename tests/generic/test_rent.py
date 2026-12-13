"""Tests for renting exactly the offer the operator named."""

import json
from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_rental import CREATED, offer_answer, request
from fake_transport import ScriptedTransport, ok, refused

from vast_engine.confirmation import Confirmation
from vast_engine.offer_validation import OfferGoneError
from vast_engine.record_store import read_record
from vast_engine.rent import rent_named_offer
from vast_engine.state_records import InstanceRecord
from vast_engine.volume_plan import VolumeIntent, VolumePlan


def test_the_offer_named_is_the_offer_accepted(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(offer_answer()), ok(CREATED)])
    record = rent_named_offer(
        scripted_client(transport),
        tmp_path,
        request(),
        Confirmation(given_in_advance=True),
    )
    assert record.vast_id == 4242
    assert record.offer_id == 77
    assert record.price_per_hour == 0.4
    assert transport.requests[1].url.endswith("/api/v0/asks/77/")


def test_an_offer_that_has_gone_fails_clearly_and_is_never_substituted(
    tmp_path: Path,
) -> None:
    transport = ScriptedTransport([ok('{"offers": []}')])
    with pytest.raises(OfferGoneError, match="name another offer"):
        rent_named_offer(
            scripted_client(transport),
            tmp_path,
            request(),
            Confirmation(given_in_advance=True),
        )
    assert len(transport.requests) == 1


def test_an_offer_taken_between_naming_and_accepting_fails_clearly(
    tmp_path: Path,
) -> None:
    gone = refused(410, "no_such_ask", "no longer available")
    transport = ScriptedTransport([ok(offer_answer()), gone])
    with pytest.raises(OfferGoneError):
        rent_named_offer(
            scripted_client(transport),
            tmp_path,
            request(),
            Confirmation(given_in_advance=True),
        )


def test_the_volume_a_rental_attaches_is_named_in_the_request(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(offer_answer()), ok(CREATED)])
    rent_named_offer(
        scripted_client(transport),
        tmp_path,
        request(
            volume_plan=VolumePlan(VolumeIntent.CREATE_VOLUME),
            mount_path="/volume",
            provision_volume=lambda: 99,
        ),
        Confirmation(given_in_advance=True),
    )
    body = transport.requests[1].body
    assert body is not None
    sent = json.loads(body)
    assert sent["volume_info"] == {
        "create_new": False,
        "volume_id": 99,
        "mount_path": "/volume",
    }
    assert "template_hash_id" not in sent


def test_the_agreed_volume_mount_is_recorded_on_the_instance(
    tmp_path: Path,
) -> None:
    transport = ScriptedTransport([ok(offer_answer()), ok(CREATED)])
    record = rent_named_offer(
        scripted_client(transport),
        tmp_path,
        request(
            volume_plan=VolumePlan(VolumeIntent.CREATE_VOLUME),
            mount_path="/volume",
            provision_volume=lambda: 99,
        ),
        Confirmation(given_in_advance=True),
    )
    stored = read_record(tmp_path, InstanceRecord, record.attempt_id)
    assert stored is not None
    assert stored.mount_path == "/volume"


def test_a_no_volume_rental_records_no_mount_path(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(offer_answer()), ok(CREATED)])
    record = rent_named_offer(
        scripted_client(transport),
        tmp_path,
        request(
            volume_plan=VolumePlan(VolumeIntent.DO_NOT_CREATE_VOLUME),
            mount_path=None,
        ),
        Confirmation(given_in_advance=True),
    )
    stored = read_record(tmp_path, InstanceRecord, record.attempt_id)
    assert stored is not None
    assert stored.mount_path is None
