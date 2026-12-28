#!/usr/bin/env python3
# Run the blacklist commands on damaged and unusable values with make pytest.
"""Each ends in an ordinary message, never a traceback."""

import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from blacklist_support import added, by_operator
from cli_blacklist_support import NOW, Operator, outcome, unused_actions
from cli_local_maintenance_support import write_config
from click.testing import CliRunner
from damaged_page_support import tear_table
from restore_preflight_support import active_database
from state_fixtures import bind

from compute_ops.cli.blacklist import blacklist_command
from compute_ops.cli.blacklist_host import Host

if TYPE_CHECKING:
    from pathlib import Path

LAST_SECOND = 253_402_300_799_000_000


@pytest.mark.parametrize(
    "change", ["added_by = 'someone'", "added_at = 9223372036854775807"]
)
def test_a_damaged_entry_is_refused_and_can_be_removed(
    tmp_path: Path, change: str
) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator(7))
    with closing(sqlite3.connect(active_database(bound.root), autocommit=True)) as raw:
        raw.execute("PRAGMA ignore_check_constraints = ON")
        raw.execute(f"UPDATE blacklist SET {change}")  # noqa: S608
    operator = Operator(tmp_path)
    refusal = (1, "", "Error: A machine blacklist entry cannot be read\n")
    assert outcome(operator.run("list")) == refusal
    assert outcome(operator.run("list", "--json", "--machine-id", "9")) == refusal
    assert outcome(operator.add("7")) == refusal
    removed = (0, "Removed vast machine 7 from the blacklist.\n", "")
    assert outcome(operator.remove("7")) == removed
    assert operator.run("list").stdout == "No machine is on the blacklist.\n"


def test_the_latest_accepted_date_is_shown(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, replace(by_operator(), added_at=LAST_SECOND))
    operator = Operator(tmp_path)
    when = "9999-12-31T23:59:59+00:00"
    assert f"| {when} |" in operator.run("list").stdout
    found = json.loads(operator.run("list", "--json").stdout)
    assert found["entries"][0]["added_at"] == when
    assert f"\nAdded: {when} by operator\n" in operator.add("7").stdout


def test_a_torn_table_is_an_ordinary_error(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator())
    tear_table(active_database(bound.root), "blacklist")
    operator = Operator(tmp_path)
    read = "Error: Cannot read state snapshot; check WAL access and integrity\n"
    assert outcome(operator.run("list")) == (1, "", read)
    failed = (
        "Error: State database operation failed: database disk image is malformed\n"
    )
    assert outcome(operator.add("7")) == (1, "", failed)
    assert outcome(operator.remove("7")) == (1, "", failed)


@pytest.mark.parametrize(
    "action",
    [
        ["add", "--provider", "vast", "7"],
        ["remove", "--provider", "vast", "7"],
        ["list"],
    ],
)
def test_a_state_dir_with_a_nul_character_is_refused(
    tmp_path: Path, action: list[str]
) -> None:
    path = write_config(tmp_path, f"{tmp_path}/a\0b")
    command = blacklist_command(lambda: Host({}, lambda: NOW, unused_actions()))
    done = CliRunner().invoke(command, [*action, "--config-file", str(path)])
    message = (
        f"Error: Cannot use state directory {tmp_path}/a\\x00b: "
        "it holds a character which no path can have\n"
    )
    assert outcome(done) == (1, "", message)
    assert list(tmp_path.iterdir()) == [path]
