#!/usr/bin/env python3
# Run the blacklist commands with refused arguments, with make pytest.
"""A usage error exits 2 before any state is looked at."""

from typing import TYPE_CHECKING

import pytest
from cli_blacklist_support import Operator

if TYPE_CHECKING:
    from pathlib import Path

ADD = ["add", "--provider", "vast"]


@pytest.mark.parametrize(
    "args",
    [
        [*ADD, number]
        for number in ("0", "1.5", "+7", " 7", "1_0", "7-9", "x", "", str(2**63))
    ]
    + [
        [*ADD, "--", "-1"],
        [*ADD, "7", "8"],
        [*ADD, "--reason", "", "7"],
        [*ADD, "--reason", " \t\n", "7"],
        ["add", "--provider", "runpod", "7"],
        ["add", "7"],
        ["remove", "--provider", "vast", "0"],
        ["remove", "--provider", "runpod", "7"],
        ["list", "--machine-id", "0"],
    ],
)
def test_usage_errors_come_before_the_state(tmp_path: Path, args: list[str]) -> None:
    operator = Operator(tmp_path)
    done = operator.run(*args)
    assert (done.exit_code, done.stdout) == (2, "")
    assert not operator.state.exists()
