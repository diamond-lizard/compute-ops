#!/usr/bin/env python3
# Check that accepted rates come from the selected root's records with make pytest.
"""Test that each live instance carries exactly the price it was accepted at."""

from decimal import Decimal
from typing import TYPE_CHECKING

from attempt_support import COMPUTE
from destroy_support import site
from report_support import client_for, completed, listed
from resource_fixtures import adopted

from vast_engine.identity import ResourceKind
from vast_engine.reconcile import reconcile

if TYPE_CHECKING:
    from pathlib import Path


def test_a_recorded_instance_carries_the_exact_price_it_was_accepted_at(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    completed(place, "9")
    (view,) = reconcile(client_for([listed(9)]), place.access).live
    assert view.rate == COMPUTE.hourly_rate
    assert isinstance(view.rate, Decimal)


def test_a_manual_instance_has_no_accepted_price(tmp_path: Path) -> None:
    place = site(tmp_path)
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    (view,) = reconcile(client_for([listed(9)]), place.access).live
    assert view.rate is None


def test_an_instance_nobody_records_has_no_accepted_price(tmp_path: Path) -> None:
    place = site(tmp_path)
    (view,) = reconcile(client_for([listed(7)]), place.access).live
    assert view.rate is None
