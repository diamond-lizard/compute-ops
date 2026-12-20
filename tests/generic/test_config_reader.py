"""Tests for reading the operator's configuration file and overriding it."""

from collections.abc import Mapping
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import pytest

from compute_ops.config.yaml_input import parse_config_text, read_config_file
from compute_ops.core.check_results import CheckStatus
from compute_ops.core.config_errors import ConfigFileMissingError, ConfigMalformedError
from compute_ops.core.config_file import config_path
from compute_ops.core.config_reader import (
    apply_overrides,
    program_section,
)
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.vast.setup_check import run_checks

if TYPE_CHECKING:
    from pathlib import Path


def test_reads_and_parses_a_file(tmp_path: Path) -> None:
    path = tmp_path / "config.yml"
    path.write_text("generic:\n  instance_disk_gb: 64\n", encoding="utf-8")
    assert read_config_file(path) == {"generic": {"instance_disk_gb": 64}}


def test_missing_file_names_the_command_that_creates_one(tmp_path: Path) -> None:
    path = tmp_path / "absent.yml"
    with pytest.raises(ConfigFileMissingError) as caught:
        read_config_file(path)
    assert str(path) in str(caught.value)
    assert "compute-ops init-config" in str(caught.value)


def test_malformed_yaml_is_reported_as_such(tmp_path: Path) -> None:
    path = tmp_path / "config.yml"
    with pytest.raises(ConfigMalformedError):
        parse_config_text("generic: [unclosed", path)


def test_a_file_that_is_not_a_mapping_is_malformed(tmp_path: Path) -> None:
    with pytest.raises(ConfigMalformedError):
        parse_config_text("just a string", tmp_path / "config.yml")


def test_an_override_wins_over_the_file(valid_config: dict[str, Any]) -> None:
    merged = apply_overrides(valid_config, {"generic.instance_disk_gb": 200})
    generic = merged["generic"]
    assert isinstance(generic, Mapping)
    assert generic["instance_disk_gb"] == 200


def test_overriding_leaves_the_original_untouched(valid_config: dict[str, Any]) -> None:
    apply_overrides(valid_config, {"generic.instance_disk_gb": 200})
    assert valid_config["generic"]["instance_disk_gb"] == 64


def test_an_override_can_create_a_setting_the_file_omits(
    valid_config: dict[str, Any],
) -> None:
    merged = apply_overrides(valid_config, {"extra.nested.value": "here"})
    assert merged["extra"] == {"nested": {"value": "here"}}


def test_a_program_section_is_returned_uninterpreted() -> None:
    data = {"example_app": {"anything": "at all"}}
    assert program_section(data, "example_app") == {"anything": "at all"}


def test_setup_uses_the_selected_config_directory_and_command(tmp_path: Path) -> None:
    env = {"XDG_CONFIG_HOME": str(tmp_path)}
    assert config_path(env) == tmp_path / "compute-ops" / "config.yml"
    tool = replace(
        DEFAULT_TOOL_IDENTITY,
        config_dir_name="example-config",
        command_name="example-admin",
    )
    config, *held_back = run_checks(env, tool=tool)
    assert config.status is CheckStatus.FAILED
    assert str(tmp_path / "example-config" / "config.yml") in config.detail
    assert "'example-admin init-config'" in config.detail
    assert [probe.status for probe in held_back] == [CheckStatus.NOT_ATTEMPTED] * 3
