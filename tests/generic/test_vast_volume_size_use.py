#!/usr/bin/env python3
# Check what a read Vast volume size feeds: storage projections, never a rental.
"""Offer capacity and requested size differ from the row's, so neither can pass."""

from dataclasses import replace
from decimal import Decimal

import pytest
from common_cost_support import rate
from common_render_rows import volume_row
from rental_selection_market_support import BASIS, NEW, USE
from rental_selection_support import EXISTING, offer
from rental_selection_terms_support import FakeVolumes
from vast_volume_size_support import listed

from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.core.rental_selection_volume import volume_choice
from compute_ops.core.reports.report_projections import (
    accepted_storage,
    current_storage,
)
from compute_ops.core.state.terms import Quote, VolumeTerms
from compute_ops.providers.vast.capacity_quotes import capacity_quote


@pytest.mark.parametrize(
    ("live", "requested", "capacity"),
    [(53, 128, 955), (200, 8, 4096), (7, 64, 64)],
)
def test_projections_use_the_rows_size_and_a_known_rate(
    live: int, requested: int, capacity: int
) -> None:
    room = {"id": 51, "machine_id": 90, "disk_space": capacity}
    priced = capacity_quote(
        {**room, "storage_cost": 2, "storage_total_cost": 1}, requested
    )
    assert priced.capacity_gb == capacity
    terms = VolumeTerms(priced.requested_gb, Decimal(2), Decimal(1), 90)
    (info,) = listed(str(live))
    row = volume_row(quote=Quote("51", "USD", terms))
    row = replace(row, observation=info)
    assert current_storage(row) is None
    accepted = accepted_storage(row)
    assert accepted is not None
    assert (accepted.size_gb, accepted.amount) == (live, Decimal(2 * live))
    known = replace(info, storage_rate=rate("3", "GB/month"))
    current = current_storage(replace(row, observation=known))
    assert current is not None
    assert (current.size_gb, current.amount) == (live, Decimal(3 * live))


def test_an_unknown_size_projects_nothing() -> None:
    (info,) = listed("53.5")
    terms = VolumeTerms(128, Decimal(2), Decimal(1), 90)
    row = volume_row(quote=Quote("51", "USD", terms))
    known = replace(info, storage_rate=rate("3", "GB/month"))
    row = replace(row, observation=known)
    assert accepted_storage(row) is None
    assert current_storage(row) is None


def test_refusing_existing_volumes_still_reads_back_a_fresh_one() -> None:
    refusing = replace(FakeVolumes(fits=False).ports(), rents_existing=False)
    text = "renting with existing volume vast:9 is not supported yet"
    with pytest.raises(SelectionError, match=text):
        volume_choice(refusing, USE, offer(), BASIS, None)
    ports = replace(FakeVolumes().ports(), rents_existing=False)
    accepted = volume_choice(ports, NEW, offer(), BASIS, None)
    basis = replace(BASIS, accepted=accepted)
    chosen = volume_choice(ports, NEW, offer(), basis, EXISTING)
    assert chosen is not None
    assert chosen.attach == EXISTING
