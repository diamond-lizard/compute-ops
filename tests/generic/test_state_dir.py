"""Tests for locating each workflow's own state directory."""

from pathlib import Path

from vast_engine.state_dir import Workflow, state_home, workflow_state_dir


def test_the_configured_state_home_is_honoured(tmp_path: Path) -> None:
    env = {"XDG_STATE_HOME": str(tmp_path)}
    assert state_home(env) == tmp_path


def test_an_empty_state_home_falls_back_to_the_convention() -> None:
    assert state_home({"XDG_STATE_HOME": "  "}) == Path.home() / ".local" / "state"


def test_an_unset_state_home_falls_back_to_the_convention() -> None:
    assert state_home({}) == Path.home() / ".local" / "state"


def test_each_workflow_gets_its_own_directory(tmp_path: Path) -> None:
    env = {"XDG_STATE_HOME": str(tmp_path)}
    development = workflow_state_dir(env, Workflow.DEVELOPMENT)
    production = workflow_state_dir(env, Workflow.PRODUCTION)
    assert development != production
    assert development.parent == production.parent


def test_both_workflows_live_under_a_directory_naming_this_tool(tmp_path: Path) -> None:
    env = {"XDG_STATE_HOME": str(tmp_path)}
    directory = workflow_state_dir(env, Workflow.PRODUCTION)
    assert directory.parent.name == "speakjump-ops"
    assert directory.name == "production"
