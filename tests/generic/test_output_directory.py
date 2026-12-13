"""Tests for preparing a run's output location on its instance."""

from pathlib import Path

import pytest
from fake_runs import RunningInstance, access_to

from vast_engine.command_runner import CommandResult
from vast_engine.output_directory import (
    OutputDirectoryError,
    ensure_output_directory,
    prepare_output_location,
    resolve_template,
)
from vast_engine.run_spec import RunSpec


def home_saying(home: str) -> RunningInstance:
    """Return an instance that answers the home question like a shell would."""

    class HomeSayer(RunningInstance):
        def answer(self, command: str) -> CommandResult:
            if command == 'printf %s "$HOME"':
                return CommandResult(0, f"{home}\n", "")
            return super().answer(command)

    return HomeSayer()


def test_a_plain_absolute_template_is_left_alone(tmp_path: Path) -> None:
    instance = home_saying("/root")
    access = access_to(instance, tmp_path)
    assert resolve_template(access, "/root/runs/out.wav") == "/root/runs/out.wav"
    assert instance.commands == []


def test_a_leading_tilde_is_resolved_against_the_remote_home(
    tmp_path: Path,
) -> None:
    access = access_to(home_saying("/root"), tmp_path)
    assert resolve_template(access, "~/runs/out.wav") == "/root/runs/out.wav"


def test_an_unresolvable_home_leaves_the_template_as_given(
    tmp_path: Path,
) -> None:
    class SilentHome(RunningInstance):
        def answer(self, command: str) -> CommandResult:
            if command == 'printf %s "$HOME"':
                return CommandResult(0, "", "")
            return super().answer(command)

    access = access_to(SilentHome(), tmp_path)
    assert resolve_template(access, "~/runs/out.wav") == "~/runs/out.wav"


def test_the_directory_is_created_through_one_command(tmp_path: Path) -> None:
    instance = home_saying("/root")
    access = access_to(instance, tmp_path)
    ensure_output_directory(access, "/root/runs")
    assert any("mkdir -p /root/runs" in c for c in instance.commands)


def test_a_failed_mkdir_raises_and_names_the_directory(tmp_path: Path) -> None:
    class MkdirFails(RunningInstance):
        def answer(self, command: str) -> CommandResult:
            if command.startswith("mkdir -p"):
                return CommandResult(1, "", "read-only filesystem")
            return super().answer(command)

    access = access_to(MkdirFails(), tmp_path)
    with pytest.raises(OutputDirectoryError) as raised:
        ensure_output_directory(access, "/root/runs")
    assert "/root/runs" in str(raised.value)
    assert "read-only filesystem" in str(raised.value)


def test_prepare_output_location_uses_the_spec_template(tmp_path: Path) -> None:
    spec = RunSpec(
        command="speak",
        working_dir="/root/work",
        requested={"output_template": "/root/runs/out-##.wav"},
    )
    instance = home_saying("/root")
    access = access_to(instance, tmp_path)
    prepare_output_location(access, spec)
    assert any("mkdir -p /root/runs" in c for c in instance.commands)
