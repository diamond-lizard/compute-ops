"""Tests for what an operator is shown before something is destroyed."""

from pathlib import Path

from vast_engine.destroy_preview import (
    DestructionPreview,
    describe_preview,
    instance_preview,
    volume_preview,
)
from vast_engine.record_store import save_record
from vast_engine.state_records import RunRecord


def preview_of(state_dir: Path) -> DestructionPreview:
    """Return the preview of destroying one instance that has run three hours."""
    return instance_preview(4242, "speakjump_ops_abc", 0.4, 3.0, state_dir)


def test_a_preview_shows_what_is_destroyed_how_long_and_what_it_cost(
    tmp_path: Path,
) -> None:
    shown = describe_preview(preview_of(tmp_path))
    assert "instance 4242" in shown
    assert "speakjump_ops_abc" in shown
    assert "running for 3.0h" in shown
    assert "$1.20 so far" in shown
    assert "cannot be undone" in shown


def test_a_run_launched_on_the_instance_is_warned_about(tmp_path: Path) -> None:
    save_record(tmp_path, RunRecord("run-1", 4242, "2026-08-17T10:00:00+00:00"))
    shown = describe_preview(preview_of(tmp_path))
    assert "not known to have finished: run-1" in shown


def test_deleting_a_volume_says_what_is_cached_on_it_and_where_it_lives() -> None:
    shown = describe_preview(volume_preview(9, "speakjump_ops_abc", 20))
    assert "volume 9" in shown
    assert "machine 20" in shown
    assert "model weights" in shown
