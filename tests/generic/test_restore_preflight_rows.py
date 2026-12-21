#!/usr/bin/env python3
# Keep readable rows and records when a read fails part way.
"""A typed reader fails mid-cursor; a real private copy lacks a binding."""

import sqlite3
from typing import TYPE_CHECKING

from deletion_support import DISK, empty_ledger
from restore_preflight_support import damage
from state_support import ACCOUNT

from compute_ops.core.recovery.preflight_evidence import capture_exposure
from compute_ops.core.recovery.preflight_gap_types import (
    GapReason,
    GapSection,
    InspectionGap,
)
from compute_ops.core.recovery.preflight_gaps import Gaps
from compute_ops.core.recovery.preflight_rows import built, rows_of
from compute_ops.core.recovery.preflight_types import DeleteExposure
from compute_ops.core.state.connections import connection
from compute_ops.core.state.transactions import atomic

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.recovery.preflight_rows import Row

ONE, TWO, THREE = ("0123456789ab4def8123456789abcde" + digit for digit in "012")


class Failing:
    """A typed reader whose cursor yields some rows and then fails."""

    def __init__(self, rows: tuple[Row, ...], error: Exception) -> None:
        """Remember the rows to yield and the failure that follows them."""
        self._rows, self._error = rows, error

    def execute(self, _sql: str, /) -> Iterator[Row]:
        """Yield the rows, then raise as a failing page read would."""
        yield from self._rows
        raise self._error


def test_failed_fetch_keeps_the_rows_already_read(tmp_path: Path) -> None:
    gaps = Gaps(tmp_path)
    reader = Failing(((ONE,), (TWO,)), sqlite3.DatabaseError("malformed page"))
    assert rows_of(reader, "SELECT", GapSection.ATTEMPTS, gaps) == [(ONE,), (TWO,)]
    assert gaps.found == [
        InspectionGap(
            path=tmp_path,
            section=GapSection.ATTEMPTS,
            reason=GapReason.UNREADABLE,
            subject=None,
        )
    ]


def test_bad_row_keeps_its_neighbours_and_names_itself(tmp_path: Path) -> None:
    def build(row: Row) -> object:
        if row[0] == TWO:
            message = "bad row"
            raise ValueError(message)
        return row[0]

    gaps = Gaps(tmp_path)
    kept = built([(ONE,), (TWO,), (THREE,)], build, GapSection.RESOURCES, gaps)
    assert kept == (ONE, THREE)
    assert [(g.section, g.reason, g.subject) for g in gaps.found] == [
        (GapSection.RESOURCES, GapReason.INVALID, TWO)
    ]


def test_dispatched_delete_without_binding_keeps_identity_and_debit(
    tmp_path: Path,
) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(DISK)
    ledger.charge(intent, DISK)
    damage(ledger.path, "DELETE FROM binding", trigger="retain_binding")
    with connection(ledger.path) as db, atomic(db, write=False):
        seen = capture_exposure(db, ledger.path)
    assert seen.volume_deletes == (
        DeleteExposure(
            account=None,
            identity=DISK.identity,
            delete_id=intent.delete_id,
            ordinal=1,
        ),
    )
    assert {(g.section, g.subject) for g in seen.gaps} == {
        (GapSection.INSTALLATION, None),
        (GapSection.DELETES, intent.delete_id),
    }
    assert ACCOUNT.account_id not in repr(seen.volume_deletes)
