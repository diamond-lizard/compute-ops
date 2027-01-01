#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_damaged_volume_price_reads.py
"""Only the two saved volume prices may be unknown; all other damage is refused."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from destroy_records import fresh_rental
from destroy_support import site
from restore_preflight_support import active_database, damage
from state_fixtures import viewed

from compute_ops.core.state.damaged_record import (
    DamagedRecordError,
    UnreadableRecordError,
)
from compute_ops.core.state.term_reads import read_terms
from compute_ops.core.state.terms import VolumeTerms
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

_ATTEMPT = "SELECT attempt_id FROM attempt WHERE kind = 'volume'"


@pytest.mark.parametrize(
    ("changed", "readable"),
    [
        ("price_per_gb_month = 'x'", (False, True)),
        ("quoted_hourly = 'x'", (True, False)),
        ("quoted_hourly = NULL", (True, False)),
        ("price_per_gb_month = '-1', quoted_hourly = '1.0'", (False, False)),
    ],
)
def test_a_damaged_price_alone_reads_as_unknown(
    tmp_path: Path, changed: str, readable: tuple[bool, bool]
) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place)
    root = place.access.root
    damage(active_database(root), f"UPDATE volume_terms SET {changed}")  # noqa: S608
    with viewed(root) as db:
        attempt = db.execute(_ATTEMPT).fetchone()[0]
        terms = read_terms(db, attempt, ResourceKind.VOLUME)
    assert isinstance(terms, VolumeTerms)
    prices = (terms.price_per_gb_month, terms.quoted_hourly)
    assert tuple(price is not None for price in prices) == readable
    assert (terms.requested_gb, terms.machine_id) == (8, 20)


@pytest.mark.parametrize("column", ["requested_gb", "machine_id"])
def test_another_damaged_field_is_still_unreadable(tmp_path: Path, column: str) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place)
    root = place.access.root
    with closing(sqlite3.connect(active_database(root), autocommit=True)) as raw:
        raw.execute("PRAGMA ignore_check_constraints = ON")
        raw.execute(f"UPDATE volume_terms SET {column} = 0")  # noqa: S608
    with viewed(root) as db:
        attempt = db.execute(_ATTEMPT).fetchone()[0]
        with pytest.raises(UnreadableRecordError):
            read_terms(db, attempt, ResourceKind.VOLUME)


def test_a_missing_row_is_still_refused(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place)
    root = place.access.root
    damage(active_database(root), "DELETE FROM volume_terms")
    with viewed(root) as db:
        attempt = db.execute(_ATTEMPT).fetchone()[0]
        with pytest.raises(DamagedRecordError, match="Missing accepted terms"):
            read_terms(db, attempt, ResourceKind.VOLUME)
