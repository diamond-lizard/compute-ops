#!/usr/bin/env python3
# Check adding, looking up, listing and removing blacklisted machines.
"""Every call runs against a real disposable installation."""

from typing import TYPE_CHECKING

from blacklist_support import added, by_operator, by_program, revision, writing
from state_fixtures import bind, viewed

from compute_ops.core.state.blacklist_reads import blacklist, listed
from compute_ops.core.state.blacklist_types import AddedBy
from compute_ops.core.state.blacklist_writes import (
    add_to_blacklist,
    remove_from_blacklist,
)
from compute_ops.maintenance import MachineIds

if TYPE_CHECKING:
    from pathlib import Path


def test_an_added_entry_is_found_and_listed_in_order(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    ten, nine = by_operator(10), by_program(9)
    other = by_operator(30, "another")
    added(bound, ten, nine, other)
    with viewed(bound.root) as db:
        assert listed(db, ten.machine) == ten
        assert listed(db, nine.machine) == nine
        assert blacklist(db) == (other, nine, ten)
    assert (ten.added_by, nine.added_by) == (AddedBy.OPERATOR, AddedBy.PROGRAM)


def test_a_listed_machine_keeps_its_first_entry(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    first = by_operator()
    added(bound, first)
    before = revision(bound)
    with writing(bound) as db:
        again = add_to_blacklist(db, (by_program(7),))
    assert (again.added, again.already_listed) == ((), (first,))
    assert revision(bound) == before
    with viewed(bound.root) as db:
        assert blacklist(db) == (first,)


def test_removal_says_how_many_machines_were_listed(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    entry, other = by_operator(), by_operator(7, "another")
    added(bound, entry, other)
    with writing(bound) as db:
        assert remove_from_blacklist(db, "vast", MachineIds.of(7)) == 1
    before = revision(bound)
    with writing(bound) as db:
        assert remove_from_blacklist(db, "vast", MachineIds.of(7)) == 0
    assert revision(bound) == before
    with viewed(bound.root) as db:
        assert listed(db, entry.machine) is None
        assert blacklist(db) == (other,)
