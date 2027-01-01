#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_damaged_rate_preflight.py
"""A restore preflight still counts a damaged instance price as unreadable."""

from typing import TYPE_CHECKING

import pytest
from damaged_rate_support import ALL, HOURLY, INBOUND, rented, saved_rates
from destroy_records import instance
from destroy_support import site
from restore_preflight_support import active_database, damage, seen
from returned_adoption_checks import keep
from returned_adoption_support import forgotten_unseen
from sighting_restore_support import backup, restore_over

from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection
from compute_ops.core.recovery.preflight_step_types import StepKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site


@pytest.mark.parametrize("sql", [HOURLY, INBOUND, ALL])
def test_a_damaged_price_of_a_recorded_instance_is_a_gap(
    tmp_path: Path, sql: str
) -> None:
    place = site(tmp_path / "s")
    rented(place.bound)
    root = place.access.root
    assert seen(root).exposure.gaps == ()
    damage(active_database(root), sql)
    before = saved_rates(root)
    gaps = seen(root).exposure.gaps
    assert [(g.section, g.reason) for g in gaps] == [
        (GapSection.TERMS, GapReason.INVALID)
    ]
    assert saved_rates(root) == before


def _unseen(place: Site) -> None:
    instance(place, unseen=True)


def _no_operation(place: Site) -> None:
    instance(place, unseen=True)
    damage(active_database(place.access.root), "DELETE FROM operation")


def _misfit(place: Site) -> None:
    instance(place, unseen=True)
    damage(active_database(place.access.root), "UPDATE resource SET native_id = '1'")


@pytest.mark.parametrize(
    ("build", "step"),
    [
        (_unseen, StepKind.DESTROY_UNPRICED_INSTANCE),
        (_misfit, StepKind.CHECK_DAMAGED_INSTANCE),
        (forgotten_unseen, StepKind.DESTROY_UNPRICED_FORGOTTEN),
        (_no_operation, None),
    ],
    ids=["recorded", "misfit", "forgotten", "no-operation"],
)
def test_an_unseen_instance_gets_the_step_which_fits_its_records(
    tmp_path: Path, build: Callable[[Site], object], step: StepKind | None
) -> None:
    place = site(tmp_path / "s")
    build(place)
    damage(active_database(place.access.root), HOURLY)
    (unread,) = seen(place.access.root).exposure.unreadable_creates
    assert (unread.usable, unread.unpriced) == (False, step)


def test_keeping_a_listed_forgotten_instance_lifts_the_restriction(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    older = backup(place)
    label = forgotten_unseen(place)
    damage(active_database(place.access.root), HOURLY)
    keep(place, label)
    assert isinstance(restore_over(tmp_path, place, older), Installed)
