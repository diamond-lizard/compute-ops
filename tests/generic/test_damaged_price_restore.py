#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_damaged_price_restore.py
"""A restore preflight still counts a damaged saved volume price as a gap."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from damaged_price_support import BOTH, HOURLY, MONTHLY, bought, saved_prices
from destroy_records import fresh_rental
from destroy_support import site
from rental_fixtures import running
from restore_preflight_support import active_database, damage, seen
from state_fixtures import bind

from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("sql", [MONTHLY, HOURLY, BOTH])
def test_a_damaged_price_of_a_recorded_volume_is_a_gap(
    tmp_path: Path, sql: str
) -> None:
    place = site(tmp_path / "s")
    bought(place.bound)
    root = place.access.root
    assert seen(root).exposure.gaps == ()
    damage(active_database(root), sql)
    before = saved_prices(root)
    gaps = seen(root).exposure.gaps
    assert [(g.section, g.reason) for g in gaps] == [
        (GapSection.TERMS, GapReason.INVALID)
    ]
    assert saved_prices(root) == before


def test_it_is_a_gap_for_the_unseen_instance_on_the_volume(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    fresh_rental(place, unseen=True)
    damage(active_database(place.access.root), MONTHLY)
    gaps = seen(place.access.root).exposure.gaps
    assert {g.section for g in gaps} == {GapSection.ATTEMPT, GapSection.TERMS}


def test_an_unresolved_volume_create_stays_unreadable(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    with running(bound, FRESH) as run:
        run.unclear()
    damage(active_database(bound.root), HOURLY)
    exposure = seen(bound.root).exposure
    assert [g.section for g in exposure.gaps] == [GapSection.ATTEMPT]
    (unread,) = exposure.unreadable_creates
    assert (unread.usable, unread.price_only) == (False, True)


def test_another_damaged_field_beside_the_price_is_not_price_only(
    tmp_path: Path,
) -> None:
    bound = bind(tmp_path)
    with running(bound, FRESH) as run:
        run.unclear()
    database = active_database(bound.root)
    damage(database, HOURLY)
    with closing(sqlite3.connect(database, autocommit=True)) as raw:
        raw.execute("PRAGMA ignore_check_constraints = ON")
        raw.execute("UPDATE volume_terms SET requested_gb = 0")
    (unread,) = seen(bound.root).exposure.unreadable_creates
    assert not unread.price_only
