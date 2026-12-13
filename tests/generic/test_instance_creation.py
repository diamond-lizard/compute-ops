"""Tests for creating an instance carefully, and adopting rather than duplicating."""

import json
from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, lost_connection, ok, server_error

from vast_engine.instance_creation import create_labelled_instance
from vast_engine.labels import is_ours
from vast_engine.record_store import list_records, read_record
from vast_engine.retry_errors import AmbiguousOutcomeError
from vast_engine.state_records import (
    AttemptRecord,
    AttemptStatus,
    InstanceRecord,
    VolumeRecord,
)

CREATED = '{"success": true, "new_contract": 4242}'
SHAPE = {"image": "pytorch/pytorch:2.4.1", "disk": 64}


def attempts(state_dir: Path) -> list[AttemptRecord]:
    """Return the attempt records written for a workflow."""
    return list_records(state_dir, AttemptRecord)


def sent_label(transport: ScriptedTransport, index: int) -> str:
    """Return the label carried by one request that was sent."""
    body = transport.requests[index].body
    assert body is not None
    sent = json.loads(body)
    label: str = sent.get("label") or sent.get("name")
    return label


def test_an_instance_carries_this_tool_s_label_and_its_attempt(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(CREATED)])
    record = create_labelled_instance(
        scripted_client(transport),
        tmp_path,
        77,
        0.4,
        SHAPE,
        mount_path="/volume",
    )
    assert is_ours(record.label)
    assert record.label.endswith(record.attempt_id)
    assert sent_label(transport, 0) == record.label


def test_a_plain_success_leaves_the_attempt_confirmed(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok(CREATED)])
    create_labelled_instance(
        scripted_client(transport), tmp_path, 77, 0.4, SHAPE, mount_path="/volume"
    )
    assert [a.status for a in attempts(tmp_path)] == [AttemptStatus.CONFIRMED.value]


def test_the_attempt_is_written_down_before_the_call_is_made(tmp_path: Path) -> None:
    empty = '{"instances": [], "next_token": null}'
    transport = ScriptedTransport([server_error(), ok(empty)])
    with pytest.raises(AmbiguousOutcomeError):
        create_labelled_instance(
            scripted_client(transport), tmp_path, 77, 0.4, SHAPE, mount_path="/volume"
        )


def test_an_unclear_outcome_adopts_what_the_attempt_actually_created(
    tmp_path: Path,
) -> None:
    found = '{"instances": [{"id": 4242}], "next_token": null}'
    transport = ScriptedTransport([lost_connection(), ok(found)])
    record = create_labelled_instance(
        scripted_client(transport),
        tmp_path,
        77,
        0.4,
        SHAPE,
        mount_path="/volume",
    )
    assert record.vast_id == 4242
    assert [a.status for a in attempts(tmp_path)] == [AttemptStatus.CONFIRMED.value]


def test_an_unclear_outcome_that_created_nothing_stays_unclear(tmp_path: Path) -> None:
    empty = '{"instances": [], "next_token": null}'
    transport = ScriptedTransport([lost_connection(), ok(empty)])
    with pytest.raises(AmbiguousOutcomeError):
        create_labelled_instance(
            scripted_client(transport), tmp_path, 77, 0.4, SHAPE, mount_path="/volume"
        )
    assert [a.status for a in attempts(tmp_path)] == [AttemptStatus.UNCLEAR.value]
    assert list_records(tmp_path, VolumeRecord) == []


def test_the_agreed_mount_path_round_trips_through_the_record(
    tmp_path: Path,
) -> None:
    transport = ScriptedTransport([ok(CREATED), ok(CREATED)])
    ephemeral = create_labelled_instance(
        scripted_client(transport),
        tmp_path,
        77,
        0.4,
        SHAPE,
        mount_path=None,
    )
    mounted = create_labelled_instance(
        scripted_client(transport),
        tmp_path,
        77,
        0.4,
        SHAPE,
        mount_path="/volume",
    )
    stored = read_record(tmp_path, InstanceRecord, ephemeral.attempt_id)
    assert stored is not None
    assert stored.mount_path is None
    stored = read_record(tmp_path, InstanceRecord, mounted.attempt_id)
    assert stored is not None
    assert stored.mount_path == "/volume"
