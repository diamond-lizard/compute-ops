#!/usr/bin/env python3
# Run the blacklist commands with refused arguments, with make pytest.
"""A usage error exits 2 before any state is looked at."""

from typing import TYPE_CHECKING

import pytest
from blacklist_support import revision
from cli_blacklist_support import Operator
from state_fixtures import bind

if TYPE_CHECKING:
    from pathlib import Path

ADD = ["add", "--provider", "vast"]
BAD = ("0", "1.5", "+7", " 7", "1_0", "x", "", str(2**63), "1,,2", ",7", "7,")
BAD_RANGES = ("9-7", "1-2-3", "5-", "0-3", "7, 8", f"1-{2**63}", "9" * 5000)


@pytest.mark.parametrize(
    "args",
    [[*ADD, number] for number in (*BAD, *BAD_RANGES)]
    + [
        [*ADD, "--", "-1"],
        [*ADD, "-5"],
        [*ADD, "1-1001"],
        [*ADD, "7", "8"],
        [*ADD, "--reason", "", "7"],
        [*ADD, "--reason", " \t\n", "7"],
        ["add", "--provider", "runpod", "7"],
        ["add", "7"],
        ["remove", "--provider", "vast", "0"],
        ["remove", "--provider", "vast", "9-7"],
        ["remove", "--provider", "runpod", "7"],
        ["list", "--machine-id", "0"],
        ["list", "--machine-id", "1,,2"],
    ],
)
def test_usage_errors_come_before_the_state(tmp_path: Path, args: list[str]) -> None:
    operator = Operator(tmp_path)
    done = operator.run(*args)
    assert (done.exit_code, done.stdout) == (2, "")
    assert not operator.state.exists()


@pytest.mark.parametrize(
    ("args", "said"),
    [
        ([*ADD, "3,9-7"], "The range '9-7' ends below its start"),
        (["remove", "--provider", "vast", "1,,2"], "Part 2 of the machine numbers"),
        (["list", "--machine-id", "3,x\x1b"], r"'x\x1b' is not a machine number"),
        ([*ADD, "1-1001"], "1-1001 covers 1,001 machines; at most 1,000 "),
    ],
)
def test_the_faulty_part_is_named_and_nothing_is_written(
    tmp_path: Path, args: list[str], said: str
) -> None:
    bound = bind(tmp_path)
    before = revision(bound)
    done = Operator(tmp_path).run(*args)
    assert (done.exit_code, done.stdout) == (2, "")
    assert said in done.stderr
    assert revision(bound) == before
