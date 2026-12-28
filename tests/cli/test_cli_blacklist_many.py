#!/usr/bin/env python3
# Run the blacklist commands on lists and ranges of machines, with make pytest.
"""Several machines are counted; one machine is named as before."""

from typing import TYPE_CHECKING

from blacklist_support import added, by_operator, by_program, revision
from cli_blacklist_support import Operator, outcome
from state_fixtures import bind, viewed

from compute_ops.core.state.blacklist_reads import blacklist

if TYPE_CHECKING:
    from pathlib import Path


def test_add_counts_the_new_and_the_already_listed(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator(7), by_program(9))
    operator = Operator(tmp_path)
    said = (
        "Added 2 vast machines to the blacklist.\nReason: bad\n"
        "2 were already on it; their entries are unchanged.\n"
    )
    assert outcome(operator.add("6-9", "--reason", "bad")) == (0, said, "")
    said = (
        "All 4 vast machines are already on the blacklist; "
        "their entries are unchanged.\n"
    )
    before = revision(bound)
    assert outcome(operator.add("6,7,8-9")) == (0, said, "")
    assert revision(bound) == before
    said = (
        "Added 1 vast machine to the blacklist.\nReason: No reason was given\n"
        "1 was already on it; its entry is unchanged.\n"
    )
    assert outcome(operator.add("9-10")) == (0, said, "")


def test_a_large_add_prints_counts_only(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    done = Operator(tmp_path).add("1-1000")
    said = "Added 1,000 vast machines to the blacklist.\nReason: No reason was given\n"
    assert outcome(done) == (0, said, "")
    with viewed(bound.root) as db:
        assert len(blacklist(db)) == 1000


def test_a_number_given_twice_is_one_machine(tmp_path: Path) -> None:
    bind(tmp_path)
    operator = Operator(tmp_path)
    said = "Added vast machine 7 to the blacklist.\nReason: No reason was given\n"
    assert outcome(operator.add("7,7-7")) == (0, said, "")
    said = "Removed vast machine 7 from the blacklist.\n"
    assert outcome(operator.remove("7,7")) == (0, said, "")
