"""Tests for the collision-safe staging mechanism."""

from pathlib import Path

import pytest
from fake_ssh import ScriptedSsh, target

from vast_engine.command_runner import CommandResult
from vast_engine.instance_access import Access
from vast_engine.run_staging import StageError, stage_files, staged_path
from vast_engine.run_workspace import RunPathOnVolumeError, RunWorkspace


def access_with(script: ScriptedSsh) -> Access:
    """Return an access bundle wired to a scripted transport."""
    return Access(transport=script, target=target(), state_dir=Path("/state"))


def workspace() -> RunWorkspace:
    """Return the workspace of one run, named for that run alone."""
    return RunWorkspace("run-abc")


def test_each_file_is_uploaded_under_its_own_name() -> None:
    script = ScriptedSsh(results=[CommandResult(0, "", "")])
    staged = stage_files(
        access_with(script),
        workspace(),
        {"input": "/local/a.txt", "voice": "/local/v.wav"},
    )
    expected = (
        "/var/lib/speakjump-ops/runs/run-abc/staged/input.txt",
        "/var/lib/speakjump-ops/runs/run-abc/staged/voice.wav",
    )
    assert tuple(sorted(staged.values())) == expected
    assert {d for _, d in script.uploads} == set(staged.values())


def test_two_runs_on_one_instance_cannot_write_over_each_other() -> None:
    one = staged_path(RunWorkspace("run-1"), "input", "/local/a.txt")
    two = staged_path(RunWorkspace("run-2"), "input", "/local/a.txt")
    assert one != two


def test_staging_nothing_is_a_supported_deliberate_case() -> None:
    script = ScriptedSsh(results=[CommandResult(0, "", "")])
    staged = stage_files(access_with(script), workspace(), {})
    assert staged == {}
    assert script.uploads == []
    assert script.commands == []


def test_nothing_may_be_staged_onto_the_persistent_volume() -> None:
    script = ScriptedSsh(results=[CommandResult(0, "", "")])
    with pytest.raises(RunPathOnVolumeError):
        stage_files(
            access_with(script),
            workspace(),
            {"input": "/local/a.txt"},
            volume_mount_path="/var/lib/speakjump-ops",
        )
    assert script.uploads == []


def test_a_failed_staging_directory_is_reported_not_swallowed() -> None:
    script = ScriptedSsh(results=[CommandResult(1, "", "mkdir: denied")])
    with pytest.raises(StageError) as raised:
        stage_files(access_with(script), workspace(), {"input": "/local/a.txt"})
    assert "mkdir: denied" in str(raised.value)
