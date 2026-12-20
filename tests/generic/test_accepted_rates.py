#!/usr/bin/env python3
# Check that accepted rates come from the selected root's records with make pytest.
"""Test that each live instance carries exactly the price it was accepted at."""

from decimal import Decimal
from typing import TYPE_CHECKING

from attempt_support import COMPUTE
from report_support import client_for, completed, listed
from resource_fixtures import adopted

from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.reconcile import reconcile

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_a_recorded_instance_carries_the_exact_price_it_was_accepted_at(
    installed_site: Site,
) -> None:
    place = installed_site
    completed(place, "9")
    (view,) = reconcile(client_for([listed(9)]), place.access).live
    assert view.rate == COMPUTE.hourly_rate
    assert isinstance(view.rate, Decimal)


def test_a_manual_instance_has_no_accepted_price(installed_site: Site) -> None:
    place = installed_site
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    (view,) = reconcile(client_for([listed(9)]), place.access).live
    assert view.rate is None


def test_an_instance_nobody_records_has_no_accepted_price(installed_site: Site) -> None:
    place = installed_site
    (view,) = reconcile(client_for([listed(7)]), place.access).live
    assert view.rate is None
