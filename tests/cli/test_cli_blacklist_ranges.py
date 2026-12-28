#!/usr/bin/env python3
# Remove and list by lists and ranges of machines, with make pytest.
"""A range of any size works, and what was not listed is counted."""

import json
from typing import TYPE_CHECKING

from blacklist_support import added, by_operator, by_program, revision
from cli_blacklist_support import Operator, outcome
from state_fixtures import bind

if TYPE_CHECKING:
    from pathlib import Path

EVERY = "1-9223372036854775807"


def test_remove_says_how_many_were_not_listed(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator(7), by_program(8), by_operator(20), by_operator(30))
    operator = Operator(tmp_path)
    said = "Removed 2 vast machines from the blacklist.\n3 were not on it.\n"
    assert outcome(operator.remove("5-9")) == (0, said, "")
    said = "Removed 1 vast machine from the blacklist.\n1 was not on it.\n"
    assert outcome(operator.remove("20,21")) == (0, said, "")
    before = revision(bound)
    refusal = (
        "Error: None of the 335 vast machines is on the blacklist; "
        "nothing was changed.\n"
    )
    assert outcome(operator.remove("100-434")) == (1, "", refusal)
    assert revision(bound) == before


def test_the_whole_range_can_be_listed_and_removed(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator(7), by_program(8))
    operator = Operator(tmp_path)
    found = json.loads(operator.run("list", "--json", "--machine-id", EVERY).stdout)
    assert [entry["machine_id"] for entry in found["entries"]] == [7, 8]
    said = (
        "Removed 2 vast machines from the blacklist.\n"
        "9,223,372,036,854,775,805 were not on it.\n"
    )
    assert outcome(operator.remove(EVERY)) == (0, said, "")


def test_list_filters_by_numbers_ranges_and_text(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator(7), by_program(8), by_operator(150))
    operator = Operator(tmp_path)
    args = ["list", "--json", "--machine-id"]
    found = json.loads(operator.run(*args, "7,100-200").stdout)
    assert [entry["machine_id"] for entry in found["entries"]] == [7, 150]
    assert found["left_out"] == 1
    found = json.loads(operator.run(*args, "8-150", "--text", "slow").stdout)
    assert [entry["machine_id"] for entry in found["entries"]] == [150]
    assert found["left_out"] == 2
    table = operator.run("list", "--machine-id", "1-6").stdout
    assert table == "No entry fits the filters.\nLeft out by the filters: 3\n"
