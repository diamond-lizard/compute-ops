"""Tests for discarding the local record of a run the operator is done with."""

from pathlib import Path

import pytest
from fake_runs import RunningInstance, access_to

from vast_engine.record_store import list_records, save_record
from vast_engine.run_errors import UnknownRunError
from vast_engine.run_launch import launch_run
from vast_engine.run_outcomes import RunOutcome
from vast_engine.run_records import delete_run
from vast_engine.run_spec import RunSpec
from vast_engine.state_records import RunRecord

SPEC = RunSpec(command="speak", working_dir="/root")


def recorded(state_dir: Path, run_id: str) -> None:
    """Record one run, so that there is something to discard."""
    save_record(
        state_dir,
        RunRecord(
            run_id=run_id,
            instance_vast_id=4242,
            launched_at="2026-08-18T09:00:00+00:00",
            requested={"output": "out.wav"},
            restart_marker="111",
        ),
    )


def test_deleting_a_record_touches_nothing_but_local_bookkeeping(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launch_run(access_to(instance, tmp_path), SPEC)
    asked_before = len(instance.commands)
    launched_before = len(instance.detached)
    delete_run(tmp_path, record.run_id, RunOutcome.SUCCEEDED)
    assert list_records(tmp_path, RunRecord) == []
    assert len(instance.commands) == asked_before
    assert len(instance.detached) == launched_before


def test_deleting_the_record_of_a_finished_run_is_unremarkable(
    tmp_path: Path,
) -> None:
    recorded(tmp_path, "done")
    assert delete_run(tmp_path, "done", RunOutcome.FAILED) is None


def test_deleting_the_record_of_a_run_still_going_is_reported(
    tmp_path: Path,
) -> None:
    recorded(tmp_path, "going")
    warning = delete_run(tmp_path, "going", RunOutcome.IN_PROGRESS)
    assert warning is not None
    assert "going" in warning


def test_deleting_a_record_of_a_run_nobody_checked_is_reported(
    tmp_path: Path,
) -> None:
    recorded(tmp_path, "unchecked")
    assert delete_run(tmp_path, "unchecked") is not None


def test_deleting_a_record_that_is_not_there_says_so(tmp_path: Path) -> None:
    with pytest.raises(UnknownRunError):
        delete_run(tmp_path, "never-launched")


def test_deleting_the_record_of_an_undetermined_run_is_reported(
    tmp_path: Path,
) -> None:
    recorded(tmp_path, "unclear")
    assert delete_run(tmp_path, "unclear", RunOutcome.UNDETERMINED) is not None
