#!/usr/bin/env python3
# Check volume deletion warnings with make pytest.
"""Volume destruction previews distinguish known and unclaimed volumes."""

from pathlib import Path

from fake_preview import areas

from vast_engine.destroy_preview import UNCLAIMED
from vast_engine.record_store import save_record
from vast_engine.state_records import VolumeRecord
from vast_engine.volume_preview import volume_preview_for


def record_volume(area: Path, vast_id: int) -> None:
    """Record one claimed volume in one workflow's own area."""
    save_record(
        area,
        VolumeRecord(
            attempt_id=f"attempt-v{vast_id}",
            label=f"volume-{vast_id}",
            offer_id=6,
            price_per_hour=0.0,
            machine_id=20,
            vast_id=vast_id,
        ),
    )


def test_unclaimed_volume_warns_of_data_loss(tmp_path: Path) -> None:
    preview = volume_preview_for(areas(tmp_path), 66)
    assert preview.label == UNCLAIMED
    assert preview.what == "volume 66"
    assert "no local record" in preview.detail
    assert "permanently erases all its data" in preview.detail


def test_a_claimed_volume_names_its_machine(tmp_path: Path) -> None:
    record_volume(areas(tmp_path)[0], 55)
    preview = volume_preview_for(areas(tmp_path), 55)
    assert preview.label == "volume-55"
    assert "machine 20" in preview.detail
    assert "permanently erases all its data" in preview.detail
