#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_local_input_damage.py
"""Damaged local inputs end in a plain message, never a traceback."""

from typing import TYPE_CHECKING

import pytest
from damaged_page_support import tear_table
from state_fixtures import bind

from compute_ops.config.effective_values import EffectiveSettingError, Inputs
from compute_ops.config.local_inputs import local_state_dir
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.recovery_snapshot import read_gate
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_a_damaged_restoration_table_is_a_state_error_at_the_gate(
    tmp_path: Path,
) -> None:
    root = bind(tmp_path).root
    tear_table(root / "active" / DATABASE, "restoration")
    with pytest.raises(StateError, match="Cannot read the recovery gate"):
        read_gate(root)


@pytest.mark.parametrize("code", [0, 0xD800, 0xDC80], ids=["nul", "high", "low"])
def test_an_unusable_user_name_is_a_setting_error(code: int) -> None:
    name = f"~a{chr(code)}b/state"
    with pytest.raises(EffectiveSettingError, match="could not expand"):
        local_state_dir(Inputs({"state_dir": name}, {}))
