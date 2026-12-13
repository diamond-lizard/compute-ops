"""Tests for launching a run that outlives the connection that started it."""

from pathlib import Path

import pytest
from fake_runs import RunningInstance, access_to

from vast_engine.command_runner import CommandResult
from vast_engine.record_store import list_records, read_record
from vast_engine.run_errors import RestartMarkerUnavailableError, RunLaunchError
from vast_engine.run_launch import launch_run
from vast_engine.run_spec import RunSpec
from vast_engine.ssh_target import SshTarget
from vast_engine.state_records import RunRecord

SPEC = RunSpec(command="speak --input one.txt", working_dir="/root/work")


class FailingLaunch(RunningInstance):
    """An instance whose connection dies just as the run is being started."""

    def launch_detached(self, target: SshTarget, command: str) -> CommandResult:
        """Report the launch as having failed."""
        del target, command
        return CommandResult(255, "", "Connection closed by remote host")


def test_a_launched_run_is_detached_from_the_connection(tmp_path: Path) -> None:
    instance = RunningInstance()
    launch_run(access_to(instance, tmp_path), SPEC)
    assert len(instance.detached) == 1
    assert "speak --input one.txt" in instance.detached[0]


def test_the_instance_is_asked_when_it_last_started_and_the_answer_recorded(
    tmp_path: Path,
) -> None:
    instance = RunningInstance(marker="770077")
    record = launch_run(access_to(instance, tmp_path), SPEC)
    assert record.restart_marker == "770077"
    assert "/proc/1/stat" in instance.commands[0]


def test_an_instance_that_will_not_say_when_it_started_launches_nothing(
    tmp_path: Path,
) -> None:
    instance = RunningInstance(marker=None)
    with pytest.raises(RestartMarkerUnavailableError):
        launch_run(access_to(instance, tmp_path), SPEC)
    assert instance.detached == []
    assert list_records(tmp_path, RunRecord) == []


def test_what_the_run_was_asked_to_produce_is_recorded_locally(
    tmp_path: Path,
) -> None:
    asked: dict[str, object] = {"inputs": ["one.txt"], "output": "/root/out-##.wav"}
    spec = RunSpec(command="speak", working_dir="/root", requested=asked)
    record = launch_run(access_to(RunningInstance(), tmp_path), spec)
    stored = read_record(tmp_path, RunRecord, record.run_id)
    assert stored is not None
    assert stored.requested == asked
    assert stored.instance_vast_id == 4242


def test_two_runs_launched_together_are_told_apart(tmp_path: Path) -> None:
    access = access_to(RunningInstance(), tmp_path)
    first = launch_run(access, SPEC)
    second = launch_run(access, SPEC)
    assert first.run_id != second.run_id
    assert len(list_records(tmp_path, RunRecord)) == 2


def test_a_run_that_could_not_be_started_is_still_recorded(tmp_path: Path) -> None:
    with pytest.raises(RunLaunchError):
        launch_run(access_to(FailingLaunch(), tmp_path), SPEC)
    assert len(list_records(tmp_path, RunRecord)) == 1
