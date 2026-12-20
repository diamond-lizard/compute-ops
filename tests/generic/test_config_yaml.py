#!/usr/bin/env python3
# Exercise the safe configuration parser and the existing setup consumer.
"""An invalid file is rejected as a whole without exposing its contents."""

from typing import TYPE_CHECKING

import pytest

from compute_ops.config.yaml_input import parse_config_text, read_config_file
from compute_ops.core.check_results import CheckStatus
from compute_ops.core.config_errors import ConfigMalformedError
from compute_ops.providers.vast.setup_check import run_checks

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("source", "position"),
    [
        ("private-marker: 1\nprivate-marker: 2\n", "line 2, column 1"),
        ("other:\n  private-marker: 1\n  'private-marker': 2\n", "line 3, column 3"),
        ("private-marker: @unreadable\n", "line 1, column 17"),
        ("private-marker: !!python/object:example.Class {}\n", "line 1, column 17"),
        ("private-marker: one\n---\nother: two\n", "line 2, column 1"),
    ],
)
def test_invalid_yaml_reports_position_but_not_raw_key_or_value(
    tmp_path: Path,
    source: str,
    position: str,
) -> None:
    path = tmp_path / "config.yml"
    with pytest.raises(ConfigMalformedError) as caught:
        parse_config_text(source, path)
    message = str(caught.value)
    assert str(path) in message
    assert position in message
    assert "private-marker" not in message
    assert "unreadable" not in message
    assert "example.Class" not in message
    assert caught.value.__suppress_context__


def test_a_valid_file_still_preserves_placeholder_null_and_plain_values(
    tmp_path: Path,
) -> None:
    path = tmp_path / "config.yml"
    path.write_text(
        "gpu_count: CHANGE_ME\nkey: null\nretry: {max_attempts: 6}\n", encoding="utf-8"
    )
    assert read_config_file(path) == {
        "gpu_count": "CHANGE_ME",
        "key": None,
        "retry": {"max_attempts": 6},
    }


def test_invalid_utf8_reports_no_source_bytes(tmp_path: Path) -> None:
    path = tmp_path / "config.yml"
    path.write_bytes(b"api: private-marker\xff")
    with pytest.raises(ConfigMalformedError, match="UTF-8") as caught:
        read_config_file(path)
    assert "private-marker" not in str(caught.value)
    assert caught.value.__suppress_context__


def test_malformed_nested_settings_stop_setup_before_any_access(tmp_path: Path) -> None:
    path = tmp_path / "compute-ops" / "config.yml"
    path.parent.mkdir()
    path.write_text(
        "ignored: {private-marker: 1, private-marker: 2}\n", encoding="utf-8"
    )
    report, *withheld = run_checks({"XDG_CONFIG_HOME": str(tmp_path)})
    assert report.status is CheckStatus.FAILED
    assert "line 1" in report.detail
    assert "private-marker" not in report.detail
    assert [item.status for item in withheld] == [CheckStatus.NOT_ATTEMPTED] * 4
