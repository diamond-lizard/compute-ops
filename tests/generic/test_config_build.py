"""Tests for validating configuration data into the typed generic structure."""

from pathlib import Path
from typing import Any

import pytest

from compute_ops.core.config_build import build_generic_config
from compute_ops.core.config_errors import (
    InvalidSettingError,
    MissingSettingError,
    PlaceholderSettingError,
    WrongTypeError,
)


def test_a_valid_configuration_becomes_a_typed_structure(
    valid_config: dict[str, Any],
) -> None:
    config = build_generic_config(valid_config)
    assert config.vast_api_key_pass_entry == "vast.ai/api-key"
    assert config.instance_disk_gb == 64
    assert config.retry.max_attempts == 6


def test_a_home_relative_key_path_is_expanded(valid_config: dict[str, Any]) -> None:
    config = build_generic_config(valid_config)
    assert config.ssh_private_key_path.is_absolute()
    assert not str(config.ssh_private_key_path).startswith("~")


def test_a_missing_setting_is_named(valid_config: dict[str, Any]) -> None:
    del valid_config["generic"]["volume_size_gb"]
    with pytest.raises(MissingSettingError, match=r"generic\.volume_size_gb"):
        build_generic_config(valid_config)


def test_a_missing_nested_setting_is_named_in_full(
    valid_config: dict[str, Any],
) -> None:
    del valid_config["generic"]["retry"]["max_attempts"]
    with pytest.raises(MissingSettingError, match=r"generic\.retry\.max_attempts"):
        build_generic_config(valid_config)


def test_a_setting_of_the_wrong_type_is_named(valid_config: dict[str, Any]) -> None:
    valid_config["generic"]["instance_disk_gb"] = "sixty four"
    with pytest.raises(WrongTypeError, match=r"generic\.instance_disk_gb"):
        build_generic_config(valid_config)


def test_a_boolean_is_not_accepted_as_a_number(valid_config: dict[str, Any]) -> None:
    valid_config["generic"]["volume_size_gb"] = True
    with pytest.raises(WrongTypeError, match=r"generic\.volume_size_gb"):
        build_generic_config(valid_config)


def test_an_unedited_placeholder_is_refused(valid_config: dict[str, Any]) -> None:
    valid_config["generic"]["vast_api_key_pass_entry"] = "CHANGE_ME/vast.ai/api-key"
    with pytest.raises(PlaceholderSettingError, match="vast_api_key_pass_entry"):
        build_generic_config(valid_config)


def test_a_relative_mount_path_is_refused(valid_config: dict[str, Any]) -> None:
    valid_config["generic"]["volume_mount_path"] = "cache"
    with pytest.raises(InvalidSettingError, match=r"generic\.volume_mount_path"):
        build_generic_config(valid_config)


def test_no_field_can_hold_the_api_key_itself(valid_config: dict[str, Any]) -> None:
    config = build_generic_config(valid_config)
    names = set(vars(config))
    forbidden = {"vast_api_key", "api_key", "token", "secret", "password"}
    assert names & forbidden == set()
    assert isinstance(config.ssh_private_key_path, Path)
