"""Tests for forgetting the record of something deliberately destroyed."""

from pathlib import Path

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from vast_engine.confirmation import Confirmation
from vast_engine.destroy_preview import (
    DestructionPreview,
    instance_preview,
    volume_preview,
)
from vast_engine.destruction import (
    destroy_instance_deliberately,
    destroy_volume_deliberately,
)
from vast_engine.record_store import list_records, save_record
from vast_engine.state_records import InstanceRecord, VolumeRecord


def preview_of(state_dir: Path) -> DestructionPreview:
    """Return the preview of destroying one instance that has run three hours."""
    return instance_preview(4242, "speakjump_ops_abc", 0.4, 3.0, state_dir)


def test_destroying_forgets_the_record_so_it_is_not_reported_as_missing(
    tmp_path: Path,
) -> None:
    save_record(tmp_path, InstanceRecord("abc", "speakjump_ops_abc", 77, 0.4, 4242))
    destroy_instance_deliberately(
        scripted_client(ScriptedTransport([ok()])),

        [tmp_path],
        4242,
        preview_of(tmp_path),
        Confirmation(given_in_advance=True),
    )
    assert list_records(tmp_path, InstanceRecord) == []


def test_deleting_a_volume_forgets_its_record_too(tmp_path: Path) -> None:
    save_record(tmp_path, VolumeRecord("abc", "speakjump_ops_abc", 333, 0.0, 20, 9))
    destroy_volume_deliberately(
        scripted_client(ScriptedTransport([ok()])),

        [tmp_path],
        9,
        volume_preview(9, "speakjump_ops_abc", 20),
        Confirmation(given_in_advance=True),
    )
    assert list_records(tmp_path, VolumeRecord) == []


def test_a_record_for_something_destroyed_elsewhere_is_left_to_be_noticed(
    tmp_path: Path,
) -> None:
    save_record(tmp_path, InstanceRecord("other", "speakjump_ops_other", 77, 0.4, 9999))
    destroy_instance_deliberately(
        scripted_client(ScriptedTransport([ok()])),

        [tmp_path],
        4242,
        preview_of(tmp_path),
        Confirmation(given_in_advance=True),
    )
    assert len(list_records(tmp_path, InstanceRecord)) == 1
