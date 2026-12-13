"""Tests for the rules by which one outcome rather than another is concluded."""

from dataclasses import replace
from pathlib import Path

from fake_runs import RunningInstance, access_to
from fake_ssh import unreachable

from vast_engine.run_check import check_run
from vast_engine.run_launch import launch_run
from vast_engine.run_outcomes import RunOutcome
from vast_engine.run_spec import RunSpec
from vast_engine.state_records import RunRecord

SPEC = RunSpec(command="speak", working_dir="/root")


def launched(instance: RunningInstance, state_dir: Path) -> RunRecord:
    """Launch a run on an instance and return the record kept of it."""
    return launch_run(access_to(instance, state_dir), SPEC)


def test_neither_a_live_process_nor_a_completion_record_is_a_failure(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launched(instance, tmp_path)
    report = check_run(access_to(instance, tmp_path), record)
    assert report.outcome is RunOutcome.FAILED
    assert report.exit_status is None


def test_a_restarted_instance_is_undetermined_however_well_the_run_went(
    tmp_path: Path,
) -> None:
    instance = RunningInstance(marker="111")
    record = launched(instance, tmp_path)
    instance.marker = "222"
    instance.status = "0"
    instance.alive = True
    assert check_run(access_to(instance, tmp_path), record).is_undetermined


def test_an_instance_that_will_not_say_when_it_started_is_undetermined(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launched(instance, tmp_path)
    instance.marker = None
    instance.status = "0"
    assert check_run(access_to(instance, tmp_path), record).is_undetermined


def test_a_run_launched_without_a_marker_is_undetermined(tmp_path: Path) -> None:
    instance = RunningInstance()
    record = replace(launched(instance, tmp_path), restart_marker=None)
    instance.status = "0"
    assert check_run(access_to(instance, tmp_path), record).is_undetermined


def test_a_completion_record_that_makes_no_sense_establishes_nothing(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launched(instance, tmp_path)
    instance.status = "killed"
    instance.alive = True
    report = check_run(access_to(instance, tmp_path), record)
    assert report.outcome is RunOutcome.IN_PROGRESS


def test_undetermined_is_never_quietly_turned_into_another_answer(
    tmp_path: Path,
) -> None:
    instance = RunningInstance()
    record = launched(instance, tmp_path)
    instance.probe_answer = unreachable()
    outcome = check_run(access_to(instance, tmp_path), record).outcome
    assert outcome not in {
        RunOutcome.IN_PROGRESS,
        RunOutcome.FAILED,
        RunOutcome.SUCCEEDED,
    }
    assert outcome is RunOutcome.UNDETERMINED


def test_checking_an_outcome_never_starts_anything(tmp_path: Path) -> None:
    instance = RunningInstance(marker="111")
    record = launched(instance, tmp_path)
    launches_at_launch = len(instance.detached)
    instance.marker = "222"
    check_run(access_to(instance, tmp_path), record)
    check_run(access_to(instance, tmp_path), record)
    assert len(instance.detached) == launches_at_launch
