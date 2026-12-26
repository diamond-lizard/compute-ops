#!/usr/bin/env python3
# Exercise path selection and generation using only disposable files.
"""Generated settings are usable, private, and never overwrite a file."""

from dataclasses import replace
from stat import S_IMODE
from typing import TYPE_CHECKING

import pytest

from compute_ops.config.generation import ConfigAlreadyExistsError, generate_config
from compute_ops.config.location import config_path
from compute_ops.config.yaml_input import read_config_file
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("value", [None, "", "relative/config"])
def test_relative_or_missing_xdg_roots_use_home(
    tmp_path: Path, value: str | None
) -> None:
    home = tmp_path / "home"
    env = {} if value is None else {"XDG_CONFIG_HOME": value, "XDG_STATE_HOME": value}
    destination = generate_config(env, home=home)
    assert destination == home / ".config/compute-ops/config.yml"
    assert read_config_file(destination)["state_dir"] == "~/.local/state/compute-ops"
    assert S_IMODE(destination.stat().st_mode) == 0o600
    assert not (home / ".local").exists()


def test_independent_xdg_roots_preserve_custom_identity_and_absolute_state(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    config = tmp_path / "xdg config"
    state = tmp_path / "xdg state"
    tool = replace(DEFAULT_TOOL_IDENTITY, config_dir_name="cfg", state_dir_name="state")
    env = {"XDG_CONFIG_HOME": str(config), "XDG_STATE_HOME": str(state)}
    destination = generate_config(env, home=home, tool=tool)
    assert destination == config / "cfg/config.yml"
    data = read_config_file(destination)
    assert data["state_dir"] == str(state / "state")
    assert data["providers"] == {"vast": {"api_key_pass_entry": "CHANGE_ME"}}
    assert data["retry"] == {
        "initial_backoff_seconds": 2,
        "max_backoff_seconds": 60,
        "max_attempts": 6,
    }
    assert (data["readiness_timeout_seconds"], data["mount_timeout_seconds"]) == (
        1200,
        120,
    )
    assert (data["new_volume_gb"], data["mount_path"]) == ("CHANGE_ME", "CHANGE_ME")
    assert not state.exists()


def test_explicit_config_path_wins_and_existing_bytes_need_not_parse(
    tmp_path: Path,
) -> None:
    selected = tmp_path / "operator.yml"
    home = tmp_path / "home"
    env = {
        "XDG_CONFIG_HOME": str(tmp_path / "xdg"),
        "XDG_STATE_HOME": str(home / "data"),
    }
    assert config_path(env, home=home, selected=selected) == selected
    assert generate_config(env, home=home, selected=selected) == selected
    assert read_config_file(selected)["state_dir"] == "~/data/compute-ops"
    existing = b"not valid YAML:\xff"
    selected.write_bytes(existing)
    with pytest.raises(ConfigAlreadyExistsError, match="already exists"):
        generate_config(env, home=home, selected=selected)
    assert selected.read_bytes() == existing
    assert not (tmp_path / "xdg").exists()


def test_dangling_symlink_destination_is_not_followed(tmp_path: Path) -> None:
    target = tmp_path / "missing"
    selected = tmp_path / "config.yml"
    selected.symlink_to(target)
    with pytest.raises(ConfigAlreadyExistsError):
        generate_config({}, home=tmp_path, selected=selected)
    assert selected.is_symlink()
    assert not target.exists()
