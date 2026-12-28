#!/usr/bin/env python3
# Remove and filter by lists and ranges on real state, for make pytest.
"""A range of any size works, and removing reads no entry."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

from blacklist_support import added, by_operator, by_program, revision
from restore_preflight_support import active_database
from state_fixtures import bind, viewed

from compute_ops.core.state.blacklist_reads import blacklist
from compute_ops.maintenance import (
    BlacklistListing,
    MachineIds,
    read_blacklist,
    unblacklist_machines,
)

if TYPE_CHECKING:
    from pathlib import Path

EVERY = MachineIds.parse("1-9223372036854775807")


def test_remove_counts_the_listed_and_keeps_the_rest(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    other = by_operator(7, "another")
    added(bound, by_operator(7), by_program(8), by_operator(20), other)
    ids = MachineIds.parse("5-9,11")
    assert unblacklist_machines(bound.root, "vast", ids) == 2
    before = revision(bound)
    assert unblacklist_machines(bound.root, "vast", ids) == 0
    assert revision(bound) == before
    with viewed(bound.root) as db:
        assert blacklist(db) == (other, by_operator(20))


def test_the_whole_range_removes_a_damaged_entry_too(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    other = by_operator(7, "another")
    added(bound, by_operator(6), by_operator(7), by_operator(2**63 - 1), other)
    with closing(sqlite3.connect(active_database(bound.root), autocommit=True)) as raw:
        raw.execute("PRAGMA ignore_check_constraints = ON")
        raw.execute(
            "UPDATE blacklist SET added_by = 'someone' "
            "WHERE provider = 'vast' AND machine_id = 7"
        )
    assert unblacklist_machines(bound.root, "vast", EVERY) == 3
    with viewed(bound.root) as db:
        assert blacklist(db) == (other,)


def test_the_list_keeps_numbers_in_the_set_which_fit_the_text(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    seven, eight, high = by_operator(7), by_program(8), by_operator(150)
    added(bound, seven, eight, high)
    ids = MachineIds.parse("7,100-200")
    kept = read_blacklist(bound.root, machine_ids=ids)
    assert kept == BlacklistListing((seven, high), 1)
    both = read_blacklist(
        bound.root, machine_ids=MachineIds.parse("8-150"), text="SLOW"
    )
    assert both == BlacklistListing((high,), 2)
    every = read_blacklist(bound.root, machine_ids=EVERY)
    assert every == BlacklistListing((seven, eight, high))
