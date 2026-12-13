"""Tests for the bookkeeping a launched run leaves behind on the instance."""

from pathlib import Path

import pytest
from fake_runs import RunningInstance, access_to

from vast_engine.record_store import list_records
from vast_engine.run_launch import launch_run
from vast_engine.run_spec import RunSpec
from vast_engine.run_workspace import RUNS_ROOT, RunPathOnVolumeError, is_on_volume
from vast_engine.state_records import RunRecord

SPEC = RunSpec(command="speak --input one.txt", working_dir="/root/work")
ON_VOLUME = RunSpec(
    command="speak",
    working_dir="/root",
    log_path="/volume/weights/run.log",
    volume_mount_path="/volume",
)


def launched_command(instance: RunningInstance, state_dir: Path) -> str:
    """Launch a run and return the command the instance was left running."""
    launch_run(access_to(instance, state_dir), SPEC)
    return instance.detached[0]


def test_the_wrapper_records_liveness_while_the_run_is_running(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launch_run(access_to(instance, tmp_path), SPEC)
    launched = instance.detached[0]
    assert "printf '%s\\n' \"$$\" > \"$PIDFILE\"" in launched
    assert f"PIDFILE={RUNS_ROOT}/{record.run_id}/pid" in launched


def test_the_outcome_is_recorded_on_every_exit_path(tmp_path: Path) -> None:
    launched = launched_command(RunningInstance(), tmp_path)
    assert "finish $?" in launched
    assert "trap 'finish 129; exit 129' HUP" in launched
    assert "trap 'finish 130; exit 130' INT" in launched
    assert "trap 'finish 143; exit 143' TERM" in launched


def test_the_completion_record_is_renamed_into_place(tmp_path: Path) -> None:
    launched = launched_command(RunningInstance(), tmp_path)
    assert '> "$STATUS.part" && mv "$STATUS.part" "$STATUS"' in launched


def test_the_run_keeps_its_own_output_and_its_own_directory(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launch_run(access_to(instance, tmp_path), SPEC)
    workspace = f"{RUNS_ROOT}/{record.run_id}"
    assert f"mkdir -p {workspace}" in instance.detached[0]
    assert f">> {workspace}/log 2>&1" in instance.detached[0]


def test_the_captured_marker_is_left_on_the_instance_too(tmp_path: Path) -> None:
    instance = RunningInstance(marker="770077")
    record = launch_run(access_to(instance, tmp_path), SPEC)
    marker_file = f"{RUNS_ROOT}/{record.run_id}/marker"
    assert f"printf '%s\\n' 770077 > {marker_file}" in instance.detached[0]


def test_nothing_a_run_writes_lands_on_the_persistent_volume(
    tmp_path: Path,
) -> None:
    spec = RunSpec(command="speak", working_dir="/root", volume_mount_path="/volume")
    instance = RunningInstance()
    launch_run(access_to(instance, tmp_path), spec)
    assert not is_on_volume(RUNS_ROOT, "/volume")
    assert "/volume" not in instance.detached[0]


def test_a_log_asked_for_on_the_volume_is_refused_before_anything_starts(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    with pytest.raises(RunPathOnVolumeError):
        launch_run(access_to(instance, tmp_path), ON_VOLUME)
    assert instance.detached == []
    assert list_records(tmp_path, RunRecord) == []


def test_a_path_beside_the_volume_is_not_mistaken_for_one_on_it() -> None:
    assert is_on_volume("/volume/speakjump4/.venv/bin/python", "/volume")
    assert is_on_volume("/volume", "/volume/")
    assert not is_on_volume("/srv/elsewhere/log", "/volume")
