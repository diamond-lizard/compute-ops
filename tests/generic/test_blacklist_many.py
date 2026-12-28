#!/usr/bin/env python3
# Add several machines at once through compute_ops.maintenance, for make pytest.
"""All are added in one step or none, with one time and reason."""

import sqlite3
from contextlib import closing
from itertools import count
from typing import TYPE_CHECKING

import pytest
from blacklist_support import added, by_operator, by_program, revision, writing
from restore_preflight_support import active_database
from state_fixtures import bind, viewed

from compute_ops.core.state.blacklist_reads import blacklist
from compute_ops.core.state.blacklist_writes import add_to_blacklist
from compute_ops.maintenance import MachineIds, blacklist_machines
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

_REFUSE_EIGHT = (
    "CREATE TEMP TRIGGER refuse_eight BEFORE INSERT ON blacklist "
    "WHEN NEW.machine_id = 8 BEGIN SELECT RAISE(ABORT, 'injected'); END"
)


def test_new_machines_share_time_and_reason_and_listed_ones_stay(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    old, automatic = by_operator(7), by_program(9)
    added(bound, old, automatic)
    before = revision(bound)
    ids = MachineIds.parse("6-10")
    clock = count(100).__next__
    done = blacklist_machines(bound.root, "vast", ids, clock, "bad")
    assert done.already_listed == (old, automatic)
    new = [(e.machine.machine_id, e.added_at, e.reason) for e in done.added]
    assert new == [(6, 100, "bad"), (8, 100, "bad"), (10, 100, "bad")]
    with viewed(bound.root) as db:
        first, second, third = done.added
        assert blacklist(db) == (first, old, second, automatic, third)
    assert revision(bound) == before + 1


def test_an_unreadable_entry_in_the_middle_adds_nothing(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    added(bound, by_operator(7))
    with closing(sqlite3.connect(active_database(bound.root), autocommit=True)) as raw:
        raw.execute("PRAGMA ignore_check_constraints = ON")
        raw.execute("UPDATE blacklist SET added_by = 'someone'")
    before = revision(bound)
    ids = MachineIds.parse("6-8")
    with pytest.raises(StateError, match="entry cannot be read"):
        blacklist_machines(bound.root, "vast", ids, count().__next__)
    with viewed(bound.root) as db:
        rows = db.execute("SELECT machine_id FROM blacklist").fetchall()
    assert [row[0] for row in rows] == [7]
    assert revision(bound) == before


def _add_until_refused(bound: Bound, reached: list[int]) -> None:
    entries = tuple(by_operator(number) for number in (6, 7, 8, 9))
    with writing(bound) as db:
        db.execute(_REFUSE_EIGHT)
        try:
            add_to_blacklist(db, entries)
        finally:
            rows = db.execute("SELECT machine_id FROM blacklist ORDER BY 1")
            reached.extend(row[0] for row in rows)


def test_a_write_which_fails_part_way_rolls_back_all(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    before = revision(bound)
    reached: list[int] = []
    with pytest.raises(sqlite3.IntegrityError, match="injected"):
        _add_until_refused(bound, reached)
    assert reached == [6, 7]
    with viewed(bound.root) as db:
        assert blacklist(db) == ()
    assert revision(bound) == before
