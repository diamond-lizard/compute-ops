#!/usr/bin/env python3
# Check restore-state's selectors with make pytest.
"""Exactly one selector is accepted, before anything is read or opened."""

from typing import NoReturn

import pytest
from click.testing import CliRunner

from compute_ops.cli.restore import restore_state_command


def _untouched() -> NoReturn:
    message = "Invalid usage must not reach the machine"
    raise AssertionError(message)


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--from", "a", "--resume"],
        ["--from", "a", "--from", "b"],
        ["--resume", "--resume"],
    ],
    ids=["neither", "both", "repeated-from", "repeated-resume"],
)
def test_anything_but_one_selector_is_a_usage_error(args: list[str]) -> None:
    result = CliRunner().invoke(restore_state_command(_untouched), args)
    assert result.exit_code == 2
    assert "exactly one of --from PATH or --resume" in result.stderr
