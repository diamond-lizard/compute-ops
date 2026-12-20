#!/usr/bin/env python3
# Verify setup checks collect independent problems and retain usable scopes.
"""Test settings validation before the existing setup runner can do I/O."""

from typing import TYPE_CHECKING

from compute_ops.config.effective_values import Inputs
from compute_ops.config.generation import generate_config
from compute_ops.config.resolve import load_inputs, resolve_command
from compute_ops.config.setup_inputs import SetupInputs

if TYPE_CHECKING:
    from pathlib import Path


def test_generated_example_reports_all_remaining_required_placeholders(
    tmp_path: Path,
) -> None:
    path = generate_config({}, home=tmp_path)
    result = resolve_command(load_inputs(path, {}), "setup-check", home=tmp_path)
    assert isinstance(result, SetupInputs)
    assert {problem.path for problem in result.errors} == {
        "gpu_count",
        "min_gpu_ram_gb",
        "disk_gb",
        "image",
        "mount_path",
        "new_volume_gb",
        "ssh_private_key_path",
        "providers.vast.api_key_pass_entry",
    }
    assert result.key_path is None
    assert not result.accesses


def test_setup_aggregates_retry_errors_and_does_not_infer_a_provider() -> None:
    raw = {"retry": {"initial_backoff_seconds": -1, "max_backoff_seconds": "CHANGE_ME"}}
    result = resolve_command(Inputs(raw, {}), "setup-check")
    assert isinstance(result, SetupInputs)
    assert {problem.path for problem in result.errors} >= {
        "state_dir",
        "charges_lookback_days",
        "mount_timeout_seconds",
        "providers",
        "retry.initial_backoff_seconds",
        "retry.max_backoff_seconds",
        "retry.max_attempts",
    }
    assert not result.accesses


def test_setup_retains_other_valid_access_despite_unrelated_problems() -> None:
    raw = {
        "retry": {
            "initial_backoff_seconds": 1,
            "max_backoff_seconds": 8,
            "max_attempts": 2,
        },
        "providers": {
            "vast": {"api_key_pass_entry": "SECRET_REFERENCE"},
            "unknown": "CHANGE_ME",
        },
    }
    result = resolve_command(Inputs(raw, {}), "setup-check")
    assert isinstance(result, SetupInputs)
    assert set(result.accesses) == {"vast"}
    assert "providers.unknown" in {problem.path for problem in result.errors}
    assert "SECRET_REFERENCE" not in repr(result)


def test_setup_reports_inverted_backoff_even_when_attempt_count_is_missing() -> None:
    raw = {"retry": {"initial_backoff_seconds": 4, "max_backoff_seconds": 2}}
    result = resolve_command(Inputs(raw, {}), "setup-check")
    assert isinstance(result, SetupInputs)
    assert {problem.path for problem in result.errors} >= {
        "retry.max_backoff_seconds",
        "retry.max_attempts",
    }
