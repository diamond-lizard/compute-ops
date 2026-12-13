"""Tests for creating a volume carefully, and admitting what cannot be told."""

import json
from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from vast_engine.adoption import LabelNotVisibleError, adopted_volume_id
from vast_engine.labels import build_label
from vast_engine.record_store import list_records
from vast_engine.state_records import AttemptRecord, AttemptStatus
from vast_engine.volume_creation import create_labelled_volume

MADE = '{"success": true, "volume_name": "V.1"}'


def attempts(state_dir: Path) -> list[AttemptRecord]:
    """Return the attempt records written for a workflow."""
    return list_records(state_dir, AttemptRecord)


def sent_label(transport: ScriptedTransport, index: int) -> str:
    """Return the label carried by one request that was sent."""
    body = transport.requests[index].body
    assert body is not None
    label: str = json.loads(body)["name"]
    return label


def test_a_volume_records_the_machine_it_can_never_leave(tmp_path: Path) -> None:
    made = '{"success": true, "volume_name": "V.1"}'
    transport = ScriptedTransport([ok(made), ok('{"volumes": []}')])
    record = create_labelled_volume(scripted_client(transport), tmp_path, 333, 128, 20)
    assert record.machine_id == 20
    assert sent_label(transport, 0) == record.label


def test_a_volume_whose_identifier_cannot_be_told_is_left_unclear(
    tmp_path: Path,
) -> None:
    made = '{"success": true, "volume_name": "V.1"}'
    transport = ScriptedTransport([ok(made), ok('{"volumes": []}')])
    record = create_labelled_volume(scripted_client(transport), tmp_path, 333, 128, 20)
    assert record.vast_id is None
    assert [a.status for a in attempts(tmp_path)] == [AttemptStatus.UNCLEAR.value]


def test_a_volume_carrying_our_label_is_found_by_that_label() -> None:
    label = build_label("abc123")
    listing = json.dumps({"volumes": [{"id": 7, "machine_id": 20, "name": label}]})
    transport = ScriptedTransport([ok(listing)])
    assert adopted_volume_id(scripted_client(transport), label) == 7


def test_volumes_reported_without_any_name_are_admitted_to_be_untellable() -> None:
    transport = ScriptedTransport([ok('{"volumes": [{"id": 7, "machine_id": 20}]}')])
    with pytest.raises(LabelNotVisibleError, match="cannot tell"):
        adopted_volume_id(scripted_client(transport), build_label("abc123"))


def test_an_account_with_no_volumes_at_all_is_an_honest_absence() -> None:
    transport = ScriptedTransport([ok('{"volumes": []}')])
    assert adopted_volume_id(scripted_client(transport), build_label("abc")) is None
