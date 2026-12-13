"""Tests for discarding records of resources vast.ai no longer has."""

import io
from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport

from vast_engine.confirmation import Confirmation, ConfirmationRequiredError
from vast_engine.forgetting import ForgetDeclinedError, forget_records
from vast_engine.http_types import HttpResponse
from vast_engine.record_store import read_record, save_record
from vast_engine.state_records import HostKeyRecord, InstanceRecord, VolumeRecord
from vast_engine.vast_client import VastClient

ABSENT = '{"instances": [], "volumes": []}'


def volume(vast_id: int) -> VolumeRecord:
    """Return one volume record carrying the given identifier."""
    return VolumeRecord(
        attempt_id=f"a{vast_id}",
        label=f"speakjump_ops_v{vast_id}",
        offer_id=5,
        price_per_hour=0.02,
        machine_id=3,
        vast_id=vast_id,
    )


def areas(tmp_path: Path) -> list[Path]:
    """Return both workflows' state directories under one temporary root."""
    return [tmp_path / "development", tmp_path / "production"]


def agreed() -> Confirmation:
    """Return a confirmation already given in advance."""
    return Confirmation(given_in_advance=True)


def answering(*bodies: str) -> VastClient:
    """Return a client answering each request with one scripted body."""
    return scripted_client(ScriptedTransport([HttpResponse(200, b) for b in bodies]))


def save_volume(area: Path, vast_id: int) -> None:
    """Write one volume record into one workflow's area."""
    save_record(area, volume(vast_id))


def test_a_vanished_volumes_record_goes_from_its_own_workflow_only(
    tmp_path: Path,
) -> None:
    save_volume(areas(tmp_path)[0], 7)
    save_volume(areas(tmp_path)[1], 8)
    forgotten = forget_records(answering(ABSENT, ABSENT), areas(tmp_path), 7, agreed())
    assert forgotten == ["volume record 'speakjump_ops_v7'"]
    assert read_record(areas(tmp_path)[0], VolumeRecord, "a7") is None
    assert read_record(areas(tmp_path)[1], VolumeRecord, "a8") == volume(8)


def test_an_instance_its_host_key_and_nothing_else_go_together(
    tmp_path: Path,
) -> None:
    area = areas(tmp_path)[0]
    save_record(area, InstanceRecord("a9", "speakjump_ops_i9", 5, 0.3, vast_id=9))
    key = HostKeyRecord(9, "SHA256:first", "2026-08-22T00:00:00")
    save_record(area, key)
    forgotten = forget_records(answering(ABSENT, ABSENT), areas(tmp_path), 9, agreed())
    assert sorted(forgotten) == [
        "host-key record",
        "instance record 'speakjump_ops_i9'",
    ]
    assert read_record(area, InstanceRecord, "a9") is None
    assert read_record(area, HostKeyRecord, "9") is None


def test_saying_no_leaves_every_record_in_place(tmp_path: Path) -> None:
    save_volume(areas(tmp_path)[0], 7)
    ask = Confirmation(input_stream=FakeTty(""), ask=lambda _: "no")
    with pytest.raises(ForgetDeclinedError):
        forget_records(answering(ABSENT, ABSENT), areas(tmp_path), 7, ask)
    assert read_record(areas(tmp_path)[0], VolumeRecord, "a7") == volume(7)


class FakeTty(io.StringIO):
    """A stream claiming somebody is reading from a terminal."""

    def isatty(self) -> bool:
        """Say yes."""
        return True


def test_without_anybody_to_ask_nothing_happens(tmp_path: Path) -> None:
    save_volume(areas(tmp_path)[0], 7)
    with pytest.raises(ConfirmationRequiredError):
        forget_records(answering(ABSENT, ABSENT), areas(tmp_path), 7, Confirmation())
    assert read_record(areas(tmp_path)[0], VolumeRecord, "a7") == volume(7)
