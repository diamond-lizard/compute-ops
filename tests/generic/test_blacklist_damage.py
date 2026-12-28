#!/usr/bin/env python3
# Check that a blacklist row which cannot be rebuilt is named as a damaged record.
"""Each case damages one row of a real installation past its constraints."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from blacklist_support import added, by_operator, by_program
from restore_preflight_support import active_database
from state_fixtures import bind, viewed

from compute_ops.core.state.blacklist_reads import blacklist, listed
from compute_ops.core.state.damaged_record import UnreadableRecordError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import BlacklistEntry


@pytest.mark.parametrize(
    ("entry", "change"),
    [
        (by_operator(), "added_by = 'someone'"),
        (by_operator(), "reason = ''"),
        (by_operator(), "added_at = -1"),
        (by_operator(), "added_at = 253402300799000001"),
        (by_operator(), "added_at = 9223372036854775807"),
        (by_operator(), "instance_id = '41'"),
        (by_operator(), "provider_message = 'said'"),
        (by_program(), "instance_id = NULL"),
        (by_program(), "provider_message = NULL"),
    ],
)
def test_a_damaged_row_is_an_unreadable_record(
    tmp_path: Path, entry: BlacklistEntry, change: str
) -> None:
    bound = bind(tmp_path)
    added(bound, entry)
    database = active_database(bound.root)
    with closing(sqlite3.connect(database, autocommit=True)) as raw:
        raw.execute("PRAGMA ignore_check_constraints = ON")
        raw.execute(f"UPDATE blacklist SET {change}")  # noqa: S608
    said = "A machine blacklist entry cannot be read"
    with viewed(bound.root) as db:
        with pytest.raises(UnreadableRecordError, match=said) as one:
            listed(db, entry.machine)
        with pytest.raises(UnreadableRecordError, match=said) as every:
            blacklist(db)
    assert isinstance(one.value.__cause__, ValueError)
    assert isinstance(every.value.__cause__, ValueError)
