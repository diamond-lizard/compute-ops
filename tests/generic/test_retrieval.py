"""Tests for turning records into reach and fetch commands."""

from pathlib import Path

from fake_client import scripted_client
from fake_transport import ScriptedTransport

from vast_engine.config_schema import GenericConfig, RetryConfig
from vast_engine.http_types import HttpResponse
from vast_engine.record_store import save_record
from vast_engine.retrieval import commands_for, instance_commands
from vast_engine.state_records import InstanceRecord, RunRecord
from vast_engine.vast_instances import get_instance

INSTANCE_ANSWER = (
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0}}'
)


def config() -> GenericConfig:
    """Return the operator's settings, pointing at a key that need not exist."""
    return GenericConfig(
        vast_api_key_pass_entry="vast/api-key",
        ssh_private_key_path=Path("/keys/to the machine"),
        instance_disk_gb=64,
        volume_size_gb=128,
        volume_mount_path="/volume",
        readiness_timeout_seconds=300,
        status_check_interval_seconds=10,
        retry=RetryConfig(1, 4, 3),
    )


def areas(tmp_path: Path) -> list[Path]:
    """Return both workflows' state directories under one temporary root."""
    return [tmp_path / "development", tmp_path / "production"]


def record_instance(area: Path, vast_id: int) -> None:
    """Record one claimed instance in one workflow's own area."""
    save_record(
        area,
        InstanceRecord(
            attempt_id=f"attempt-{vast_id}",
            label=f"speakjump_ops_a{vast_id}",
            offer_id=5,
            price_per_hour=0.3,
            vast_id=vast_id,
        ),
    )


def record_run(area: Path, instance_vast_id: int, template: str) -> None:
    """Record one launched run asked for the given output template."""
    save_record(
        area,
        RunRecord(
            run_id=f"run-{template}",
            instance_vast_id=instance_vast_id,
            launched_at="2026-08-22T00:00:00",
            requested={"output_template": template},
        ),
    )


def test_commands_name_the_key_and_the_run_output(tmp_path: Path) -> None:
    area = areas(tmp_path)[1]
    record_instance(area, 9)
    record_run(area, 9, "/runs/prod/out-0001.wav")
    client = scripted_client(ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER)]))
    record = get_instance(client, 9)
    assert record is not None
    commands = instance_commands(
        config(),
        areas(tmp_path),
        9,
        record,
    )
    assert commands["reach"] is not None
    assert commands["reach"].startswith("ssh ")
    assert "/keys/to the machine" in commands["reach"]
    assert commands["fetch"] is not None
    assert commands["fetch"].endswith("root@proxy:/runs/prod/out-0001.wav .")


def test_an_instance_no_record_claims_gives_no_commands(tmp_path: Path) -> None:
    client = scripted_client(ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER)]))
    record = get_instance(client, 9)
    assert record is not None
    commands = instance_commands(
        config(),
        areas(tmp_path),
        9,
        record,
    )
    assert commands == {"reach": None, "fetch": None}


def test_a_run_without_a_template_fetches_nothing(tmp_path: Path) -> None:
    area = areas(tmp_path)[0]
    record_instance(area, 9)
    save_record(
        area,
        RunRecord(
            run_id="run-x",
            instance_vast_id=9,
            launched_at="2026-08-22T00:00:00",
        ),
    )
    client = scripted_client(ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER)]))
    record = get_instance(client, 9)
    assert record is not None
    commands = instance_commands(
        config(),
        areas(tmp_path),
        9,
        record,
    )
    assert commands["reach"] is not None
    assert commands["fetch"] is None


def test_commands_for_still_fetches_its_own_record(tmp_path: Path) -> None:
    area = areas(tmp_path)[1]
    record_instance(area, 9)
    commands = commands_for(
        scripted_client(ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER)])),
        config(),
        area,
        9,
        None,
    )
    assert commands["reach"] is not None
    assert commands["fetch"] is None
