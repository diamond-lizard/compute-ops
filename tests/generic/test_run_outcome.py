"""Tests for the four things that can be said about a launched run."""

from pathlib import Path

from fake_runs import RunningInstance, access_to
from fake_ssh import ready, unreachable

from vast_engine.run_check import check_run
from vast_engine.run_launch import launch_run
from vast_engine.run_outcomes import RunOutcome, RunReport
from vast_engine.run_spec import RunSpec
from vast_engine.state_records import RunRecord

SPEC = RunSpec(command="speak", working_dir="/root")


def launched(instance: RunningInstance, state_dir: Path) -> RunRecord:
    """Launch a run on an instance and return the record kept of it."""
    return launch_run(access_to(instance, state_dir), SPEC)


def checked(
    instance: RunningInstance,
    record: RunRecord,
    state_dir: Path,
) -> RunReport:
    """Ask what became of a run, on an instance in whatever state it is in."""
    return check_run(access_to(instance, state_dir), record)


def test_a_run_whose_process_is_still_alive_is_still_in_progress(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launched(instance, tmp_path)
    instance.alive = True
    assert checked(instance, record, tmp_path).outcome is RunOutcome.IN_PROGRESS


def test_a_run_that_recorded_a_zero_exit_status_succeeded(tmp_path: Path) -> None:
    instance = RunningInstance()
    record = launched(instance, tmp_path)
    instance.status = "0"
    report = checked(instance, record, tmp_path)
    assert report.outcome is RunOutcome.SUCCEEDED
    assert report.exit_status == 0


def test_a_run_that_recorded_a_non_zero_exit_status_failed(tmp_path: Path) -> None:
    instance = RunningInstance()
    record = launched(instance, tmp_path)
    instance.status = "17"
    report = checked(instance, record, tmp_path)
    assert report.outcome is RunOutcome.FAILED
    assert report.exit_status == 17


def test_an_instance_that_cannot_be_reached_leaves_the_outcome_undetermined(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launched(instance, tmp_path)
    instance.probe_answer = unreachable()
    assert checked(instance, record, tmp_path).is_undetermined


def test_a_run_survives_a_lost_connection_and_is_found_going_afterwards(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launched(instance, tmp_path)
    instance.alive = True
    instance.probe_answer = unreachable()
    assert checked(instance, record, tmp_path).is_undetermined
    instance.probe_answer = ready()
    assert checked(instance, record, tmp_path).outcome is RunOutcome.IN_PROGRESS
