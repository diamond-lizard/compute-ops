#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_mount_timeout.py
"""An invalid mount timeout stops setup and attached rentals, not unattached ones."""

from typing import TYPE_CHECKING

import pytest
from cli_rent_support import Machine

from compute_ops.config.effective_values import Inputs
from compute_ops.config.resolve import resolve_command
from compute_ops.config.setup_inputs import SetupInputs

if TYPE_CHECKING:
    from pathlib import Path

INVALID: list[object] = [0, -1, 1.5, "120", True]
SAID = "mount_timeout_seconds: expected a positive integer"
NEW = ("--create-volume", "--new-volume-gb", "8", "--mount-path", "/data")
OLD = ("--volume", "vast:9", "--mount-path", "/data")


@pytest.mark.parametrize("args", [NEW, OLD], ids=["new", "existing"])
@pytest.mark.parametrize("value", INVALID)
def test_an_invalid_mount_timeout_stops_an_attached_rental_before_spending(
    tmp_path: Path, args: tuple[str, ...], value: object
) -> None:
    machine = Machine(tmp_path)
    done = machine.run("vast:77", *args, "--yes", mount_timeout_seconds=value)
    assert done.exit_code == 1, done.stderr
    assert SAID in done.stderr
    assert machine.untouched() == []


@pytest.mark.parametrize("value", [*INVALID, "CHANGE_ME"])
def test_a_bad_mount_timeout_does_not_affect_an_unattached_rental(
    tmp_path: Path, value: object
) -> None:
    machine = Machine(tmp_path)
    done = machine.run("vast:77", "--yes", mount_timeout_seconds=value)
    assert done.exit_code == 0, done.stderr
    assert machine.creates() == 1


@pytest.mark.parametrize("value", INVALID)
def test_setup_reports_an_invalid_mount_timeout(value: object) -> None:
    inputs = Inputs({"mount_timeout_seconds": value}, {})
    result = resolve_command(inputs, "setup-check")
    assert isinstance(result, SetupInputs)
    assert SAID in [str(problem) for problem in result.errors]
