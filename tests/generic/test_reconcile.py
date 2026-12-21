"""Tests for comparing vast.ai's account against the selected root's records."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import COMPUTE
from report_support import OURS, THEIRS, client_for, completed, listed
from resource_fixtures import adopted
from state_fixtures import committed, viewed
from state_support import SECOND

from compute_ops.core.reconcile_types import is_settled
from compute_ops.core.state import bindings
from compute_ops.core.state.locks import writer
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.reconcile import reconcile

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

FOUND = ResourceId("vast", "4242")


def test_a_recorded_instance_that_still_exists_is_settled(installed_site: Site) -> None:
    place = installed_site
    completed(place, "4242")
    result = reconcile(client_for([listed(4242)]), place.access)
    assert is_settled(result)
    assert [view.ref for view in result.live] == [FOUND]
    assert result.live[0].rate == COMPUTE.hourly_rate


def test_a_labelled_resource_nothing_records_is_unattributable(
    installed_site: Site,
) -> None:
    place = installed_site
    result = reconcile(client_for([listed(4242)]), place.access)
    assert [view.label for view in result.unattributable] == [OURS]
    assert result.vanished == ()
    assert result.live[0].rate is None


def test_the_same_number_of_another_kind_accounts_for_nothing(
    installed_site: Site,
) -> None:
    place = installed_site
    adopted(place.bound, "4242", ResourceKind.VOLUME)
    result = reconcile(client_for([listed(4242)]), place.access)
    assert [view.kind for view in result.unattributable] == [ResourceKind.INSTANCE]
    assert [(v.kind, v.ref) for v in result.vanished] == [(ResourceKind.VOLUME, FOUND)]


def test_the_same_number_at_another_provider_accounts_for_nothing(
    installed_site: Site,
) -> None:
    place = installed_site
    root = place.bound.root
    with writer(root) as owner, committed(owner, place.bound.account) as db:
        bindings.bind(db, SECOND)
    adopted(replace(place.bound, account=SECOND), "4242", ResourceKind.INSTANCE)
    result = reconcile(client_for([listed(4242)]), place.access)
    assert [view.ref for view in result.unattributable] == [FOUND]
    assert result.vanished == ()
    with viewed(root) as db:
        assert len(recorded_all(db)) == 1


def test_a_record_for_something_the_account_no_longer_has_is_vanished(
    installed_site: Site,
) -> None:
    place = installed_site
    kept = completed(place, "4242")
    result = reconcile(client_for([]), place.access)
    assert [view.label for view in result.vanished] == [kept.target.label]
    with viewed(place.bound.root) as db:
        assert recorded_all(db) == (kept,)


def test_somebody_else_s_resources_are_left_entirely_alone(
    installed_site: Site,
) -> None:
    place = installed_site
    result = reconcile(client_for([listed(1, THEIRS, 3)]), place.access)
    assert is_settled(result)
    assert result.live == ()
