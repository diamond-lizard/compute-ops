"""Tests for the status listing: cost, machine, and how to be reached."""

from pathlib import Path

from fake_client import scripted_client
from fake_transport import ScriptedTransport

from vast_engine.config_schema import GenericConfig, RetryConfig
from vast_engine.http_types import HttpResponse
from vast_engine.reconcile_types import Reconciliation, ResourceView
from vast_engine.record_store import save_record
from vast_engine.state_records import InstanceRecord
from vast_engine.status_view import status_rows

INSTANCE_ANSWER = (
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0}}'
)
GONE_ANSWER = '{"instances": null}'
NOW = 1_787_007_200.0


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


def report_with_instance_and_volume() -> Reconciliation:
    """Return a comparison finding one live instance and one live volume."""
    return Reconciliation(
        live=(
            ResourceView("instance", "speakjump_ops_a9", vast_id=9, machine_id=6),
            ResourceView("volume", "speakjump_ops_v1", vast_id=55, machine_id=1),
        ),
    )


def test_rows_carry_machine_cost_and_commands(tmp_path: Path) -> None:
    record_instance(areas(tmp_path)[0], 9)
    rows = status_rows(
        scripted_client(ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER)])),
        config(),
        report_with_instance_and_volume(),
        areas(tmp_path),
        NOW,
    )
    assert rows[1] == {"label": "speakjump_ops_v1", "machine_id": 1}
    row = rows[0]
    assert row["machine_id"] == 6
    assert row["price_per_hour"] == 0.3
    estimate = row["cost_estimate"]
    assert isinstance(estimate, str)
    assert "2.0h" in estimate
    assert "$0.60 so far" in estimate
    assert "fetch" not in row
    reach = row["reach"]
    assert isinstance(reach, str)
    assert "/keys/to the machine" in reach


def test_an_instance_nobody_claims_shows_neither_cost_nor_commands(
    tmp_path: Path,
) -> None:
    report = Reconciliation(
        live=(ResourceView("instance", "speakjump_ops_x9", vast_id=9, machine_id=6),),
    )
    rows = status_rows(
        scripted_client(ScriptedTransport([HttpResponse(200, INSTANCE_ANSWER)])),
        config(),
        report,
        areas(tmp_path),
        NOW,
    )
    row = rows[0]
    assert row["reach"] is None
    assert "fetch" not in row
    assert "price_per_hour" not in row
    assert "cost_estimate" not in row


def test_an_instance_the_account_dropped_says_so_instead_of_guessing(
    tmp_path: Path,
) -> None:
    rows = status_rows(
        scripted_client(ScriptedTransport([HttpResponse(200, GONE_ANSWER)])),
        config(),
        report_with_instance_and_volume(),
        areas(tmp_path),
        NOW,
    )
    assert rows[0]["note"] == "vast.ai no longer lists this instance"
    assert "price_per_hour" not in rows[0]
    assert "reach" not in rows[0]
    assert rows[1] == {"label": "speakjump_ops_v1", "machine_id": 1}
