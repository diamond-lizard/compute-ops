"""Shared local instance evidence and provider replies for preview tests."""

from pathlib import Path

from vast_engine.record_store import save_record
from vast_engine.state_records import InstanceRecord

NO_START_ANSWER = '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100}}'
NOW = 1_787_007_200.0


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
