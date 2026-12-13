"""Tests for reading, listing, updating and deleting local records."""

from dataclasses import replace
from pathlib import Path

from vast_engine.record_store import (
    delete_record,
    list_records,
    read_record,
    save_record,
)
from vast_engine.state_records import HostKeyRecord, InstanceRecord, VolumeRecord

INSTANCE = InstanceRecord(
    attempt_id="a1",
    label="speakjump-ops/a1",
    offer_id=12840173,
    price_per_hour=0.784,
)

VOLUME = VolumeRecord(
    attempt_id="v1",
    label="speakjump-ops/v1",
    offer_id=99,
    price_per_hour=0.02,
    machine_id=41207,
)

HOST_KEY = HostKeyRecord(
    instance_vast_id=9964217,
    fingerprint="SHA256:example",
    recorded_at="2026-08-17T11:02:44+00:00",
)


def test_an_instance_record_survives_a_round_trip(tmp_path: Path) -> None:
    save_record(tmp_path, INSTANCE)
    assert read_record(tmp_path, InstanceRecord, "a1") == INSTANCE


def test_a_volume_record_survives_a_round_trip(tmp_path: Path) -> None:
    save_record(tmp_path, VOLUME)
    assert read_record(tmp_path, VolumeRecord, "v1") == VOLUME


def test_a_host_key_is_retrieved_by_instance_id(tmp_path: Path) -> None:
    save_record(tmp_path, HOST_KEY)
    assert read_record(tmp_path, HostKeyRecord, "9964217") == HOST_KEY


def test_reading_an_unknown_record_gives_nothing(tmp_path: Path) -> None:
    assert read_record(tmp_path, InstanceRecord, "never-existed") is None


def test_listing_a_kind_never_written_gives_nothing(tmp_path: Path) -> None:
    assert list_records(tmp_path, InstanceRecord) == []


def test_saving_again_updates_rather_than_duplicates(tmp_path: Path) -> None:
    save_record(tmp_path, INSTANCE)
    save_record(tmp_path, replace(INSTANCE, vast_id=9964217))
    stored = list_records(tmp_path, InstanceRecord)
    assert len(stored) == 1
    assert stored[0].vast_id == 9964217


def test_kinds_do_not_disturb_one_another(tmp_path: Path) -> None:
    save_record(tmp_path, INSTANCE)
    save_record(tmp_path, VOLUME)
    assert len(list_records(tmp_path, InstanceRecord)) == 1
    assert len(list_records(tmp_path, VolumeRecord)) == 1


def test_deleting_reports_whether_there_was_anything_to_delete(tmp_path: Path) -> None:
    save_record(tmp_path, INSTANCE)
    assert delete_record(tmp_path, InstanceRecord, "a1") is True
    assert delete_record(tmp_path, InstanceRecord, "a1") is False
    assert read_record(tmp_path, InstanceRecord, "a1") is None


def test_one_workflow_cannot_see_another_workflows_records(tmp_path: Path) -> None:
    development = tmp_path / "development"
    production = tmp_path / "production"
    save_record(development, INSTANCE)
    assert read_record(development, InstanceRecord, "a1") == INSTANCE
    assert read_record(production, InstanceRecord, "a1") is None
