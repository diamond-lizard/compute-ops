#!/usr/bin/env python3
# Import these instance fixtures in preview, retrieval and status tests.
"""Shared local instance evidence and provider replies for preview tests."""

from pathlib import Path

from vast_engine.config_schema import GenericConfig, RetryConfig
from vast_engine.record_store import save_record
from vast_engine.state_records import InstanceRecord

INSTANCE_ANSWER = (
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0}}'
)
NO_START_ANSWER = '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100}}'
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
            label=f"instance-{vast_id}",
            offer_id=5,
            price_per_hour=0.3,
            vast_id=vast_id,
        ),
    )
