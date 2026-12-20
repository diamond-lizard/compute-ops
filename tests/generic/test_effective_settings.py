#!/usr/bin/env python3
# Verify scoped settings without opening credentials, provider, or state.
"""Only the winning value and the current dependency group are validated."""

from typing import TYPE_CHECKING

import pytest

from compute_ops.config.effective_values import EffectiveSettingError, Inputs
from compute_ops.config.gpu_inputs import gpu_requirement
from compute_ops.config.local_inputs import local_state_dir
from compute_ops.config.read_access import read_access

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("bad", ["CHANGE_ME", "private-value", True, 0, -1, None])
def test_flag_replaces_invalid_file_but_invalid_flag_never_falls_back(
    bad: object,
) -> None:
    fields: dict[str, object] = {"min_gpu_ram_gb": 12.5, "disk_gb": 80}
    resolved = gpu_requirement(Inputs({**fields, "gpu_count": bad}, {"gpu_count": 2}))
    assert resolved.gpu_count == 2
    with pytest.raises(EffectiveSettingError) as failure:
        gpu_requirement(Inputs({**fields, "gpu_count": 2}, {"gpu_count": bad}))
    assert failure.value.path == "gpu_count"
    assert failure.value.option == "--gpu-count"
    assert "private-value" not in str(failure.value)


@pytest.mark.parametrize("invalid", [float("inf"), float("nan"), True, "12.5", 0])
def test_ram_rejects_nonfinite_or_non_numeric_inputs(invalid: object) -> None:
    data = {"gpu_count": 1, "disk_gb": 80, "min_gpu_ram_gb": invalid}
    with pytest.raises(EffectiveSettingError, match="positive finite RAM"):
        gpu_requirement(Inputs(data, {}))


def test_local_state_is_explicit_and_never_uses_provider_or_argument_values(
    tmp_path: Path,
) -> None:
    file = {"state_dir": "~//operator/area", "providers": "CHANGE_ME", "retry": -1}
    resolved = local_state_dir(Inputs(file, {"state_dir": "elsewhere"}), home=tmp_path)
    assert resolved == tmp_path / "operator/area"
    with pytest.raises(EffectiveSettingError, match="state_dir: is required"):
        local_state_dir(Inputs({}, {"state_dir": "elsewhere"}), home=tmp_path)
    assert not resolved.exists()


@pytest.mark.parametrize(
    ("retry", "location", "reason"),
    [
        ("CHANGE_ME", "retry", "replace CHANGE_ME"),
        ({}, "retry.initial_backoff_seconds", "is required"),
        ([], "retry", "expected a settings group"),
        (
            {"initial_backoff_seconds": 4, "max_backoff_seconds": 2},
            "retry.max_backoff_seconds",
            "must not be below retry.initial_backoff_seconds",
        ),
    ],
)
def test_missing_or_unfilled_read_policy_has_dotted_diagnostics(
    retry: object,
    location: str,
    reason: str,
) -> None:
    file = {
        "retry": retry,
        "providers": {"vast": {"api_key_pass_entry": "secret-reference"}},
    }
    with pytest.raises(EffectiveSettingError) as failure:
        read_access(Inputs(file, {}), "vast")
    assert failure.value.path == location
    assert reason in str(failure.value)
    assert "secret-reference" not in str(failure.value)
