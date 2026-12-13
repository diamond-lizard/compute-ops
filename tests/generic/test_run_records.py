"""Tests for reading the local record of runs back, and discarding one."""

from pathlib import Path

import pytest
from fake_runs import RunningInstance, access_to

from vast_engine.record_store import save_record
from vast_engine.run_errors import NoRunsRecordedError, UnknownRunError
from vast_engine.run_launch import launch_run
from vast_engine.run_records import describe_run, get_run, list_runs, resolve_run
from vast_engine.run_spec import RunSpec
from vast_engine.state_records import RunRecord

SPEC = RunSpec(command="speak", working_dir="/root", requested={"output": "out.wav"})


def recorded(state_dir: Path, run_id: str, launched_at: str) -> RunRecord:
    """Record one run launched at a given moment, and return it."""
    record = RunRecord(
        run_id=run_id,
        instance_vast_id=4242,
        launched_at=launched_at,
        requested={"output": f"{run_id}.wav"},
        restart_marker="111",
    )
    save_record(state_dir, record)
    return record


def test_runs_are_listed_most_recently_launched_first(tmp_path: Path) -> None:
    recorded(tmp_path, "older", "2026-08-17T09:00:00+00:00")
    recorded(tmp_path, "newest", "2026-08-18T09:00:00+00:00")
    recorded(tmp_path, "middle", "2026-08-17T21:00:00+00:00")
    assert [record.run_id for record in list_runs(tmp_path)] == [
        "newest",
        "middle",
        "older",
    ]


def test_a_listed_run_says_enough_to_tell_it_from_another(tmp_path: Path) -> None:
    described = describe_run(recorded(tmp_path, "abc", "2026-08-18T09:00:00+00:00"))
    assert "abc" in described
    assert "2026-08-18T09:00:00+00:00" in described
    assert "4242" in described
    assert "output=abc.wav" in described


def test_asking_for_no_particular_run_means_the_most_recent(tmp_path: Path) -> None:
    recorded(tmp_path, "older", "2026-08-17T09:00:00+00:00")
    recorded(tmp_path, "newest", "2026-08-18T09:00:00+00:00")
    assert resolve_run(tmp_path, None).run_id == "newest"
    assert resolve_run(tmp_path, "older").run_id == "older"


def test_asking_about_a_run_nobody_launched_says_so(tmp_path: Path) -> None:
    with pytest.raises(NoRunsRecordedError):
        resolve_run(tmp_path, None)
    with pytest.raises(UnknownRunError):
        get_run(tmp_path, "never-launched")


def test_the_whole_record_of_a_named_run_comes_back(tmp_path: Path) -> None:
    record = launch_run(access_to(RunningInstance(), tmp_path), SPEC)
    assert get_run(tmp_path, record.run_id).requested == {"output": "out.wav"}
