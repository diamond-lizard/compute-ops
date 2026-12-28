#!/usr/bin/env python3
# Start the root command on the blacklist commands in fresh interpreters.
"""The root lists the group, and help loads no library."""

import json
from typing import TYPE_CHECKING

import pytest
from test_cli_entry import CHILD, HEAVY, child

if TYPE_CHECKING:
    from pathlib import Path

GROUP = "compute_ops.cli.blacklist"


@pytest.mark.parametrize(
    ("args", "code", "leaf", "shown"),
    [
        (["--help"], 0, None, "Add, remove or list blacklisted machines."),
        (["blacklist", "--help"], 0, GROUP, "rent-instance refuses a listed machine"),
        (["blacklist"], 2, GROUP, "remove"),
        (["blacklist", "add", "--help"], 0, GROUP, "--reason"),
        (["blacklist", "remove", "--help"], 0, GROUP, "--provider"),
        (["blacklist", "list", "--help"], 0, GROUP, "--machine-id"),
    ],
)
def test_the_group_is_listed_and_loaded_only_when_named(
    args: list[str], code: int, leaf: str | None, shown: str, tmp_path: Path
) -> None:
    done = child(CHILD, args, tmp_path)
    report = json.loads(done.stdout.splitlines()[-1])
    assert report["code"] == code
    assert shown in done.stdout + done.stderr
    assert not HEAVY & set(report["loaded"])
    assert (GROUP in report["loaded"]) == (leaf == GROUP)
    assert list(tmp_path.iterdir()) == []
