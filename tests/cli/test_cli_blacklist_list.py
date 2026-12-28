#!/usr/bin/env python3
# Run blacklist list against real disposable state with make pytest.
"""Filters are plain text and stored text cannot break or steer the output."""

import json
import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from blacklist_support import added, by_operator, by_program
from cli_blacklist_support import Operator
from restore_preflight_support import active_database
from state_fixtures import bind

if TYPE_CHECKING:
    from pathlib import Path

HEAD = "| provider | machine | added (UTC)"


@pytest.mark.parametrize(
    ("args", "kept"),
    [
        (["--machine-id", "7"], [7]),
        (["--text", "SLOW"], [7, 70]),
        (["--text", "error"], [8]),
        (["--text", ".*"], [70]),
        (["--machine-id", "70", "--text", "boot"], []),
    ],
)
def test_filters_keep_matches_and_count_the_others(
    tmp_path: Path, args: list[str], kept: list[int]
) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator(7), by_program(8, "Boot ERROR"))
    operator = Operator(tmp_path)
    assert operator.add("70", "--reason", "Slow .* network").exit_code == 0
    found = json.loads(operator.run("list", "--json", *args).stdout)
    assert [entry["machine_id"] for entry in found["entries"]] == kept
    assert found["left_out"] == 3 - len(kept)
    table = operator.run("list", *args).stdout.splitlines()
    assert table[-1] == f"Left out by the filters: {3 - len(kept)}"
    assert len(table) == (len(kept) + 3 if kept else 2)
    assert kept or table[0] == "No entry fits the filters."


def test_the_table_has_every_field_in_stored_order(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_program(8), by_operator(7))
    done = Operator(tmp_path).run("list")
    lines = done.stdout.splitlines()
    cells = [[cell.strip() for cell in line.split("|")[1:-1]] for line in lines]
    when = "1970-01-01T00:00:00+00:00"
    assert lines[0].startswith(HEAD)
    assert cells[0][3:] == ["added by", "reason", "instance", "provider message"]
    assert cells[2:] == [
        ["vast", "7", when, "operator", "slow disk", "-", "-"],
        ["vast", "8", when, "program", "startup failed", "41", "boot failed"],
    ]


def test_control_characters_and_pipes_are_escaped(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_program(8))
    with closing(sqlite3.connect(active_database(bound.root), autocommit=True)) as raw:
        raw.execute(
            "UPDATE blacklist SET reason = ?, instance_id = ?, provider_message = ?",
            ("a|b\x1b[31m\nc", "4\r1", "d\x9be"),
        )
    operator = Operator(tmp_path)
    table = operator.run("list").stdout
    assert table.count("\n") == 3
    assert not {"\x1b", "\r", "\x9b"} & set(table)
    assert all(shown in table for shown in (r"a\|b\x1b[31m\nc", r"4\r1", r"d\x9be"))
    text = operator.run("list", "--json").stdout
    assert not {"\x1b", "\x9b"} & set(text)
    assert json.loads(text)["entries"][0]["reason"] == "a|b\x1b[31m\nc"
    again = operator.add("8").stdout
    assert again.count("\n") == 3
    assert r"Reason: a|b\x1b[31m\nc" in again
