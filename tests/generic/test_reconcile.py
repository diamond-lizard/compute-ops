"""Tests for comparing vast.ai's account against the selected root's records."""

from dataclasses import replace
from typing import TYPE_CHECKING

from attempt_support import COMPUTE
from destroy_support import site
from report_support import OURS, THEIRS, client_for, completed, listed
from resource_fixtures import adopted
from state_fixtures import committed, viewed
from state_support import SECOND

from vast_engine.identity import ResourceKind
from vast_engine.reconcile import reconcile
from vast_engine.reconcile_types import is_settled
from vast_engine.state import bindings
from vast_engine.state.locks import writer
from vast_engine.state.resource_inventory import recorded_all

if TYPE_CHECKING:
    from pathlib import Path


def test_a_recorded_instance_that_still_exists_is_settled(tmp_path: Path) -> None:
    place = site(tmp_path)
    completed(place, "4242")
    result = reconcile(client_for([listed(4242)]), place.access)
    assert is_settled(result)
    assert [view.vast_id for view in result.live] == [4242]
    assert result.live[0].rate == COMPUTE.hourly_rate


def test_a_labelled_resource_nothing_records_is_unattributable(tmp_path: Path) -> None:
    place = site(tmp_path)
    result = reconcile(client_for([listed(4242)]), place.access)
    assert [view.label for view in result.unattributable] == [OURS]
    assert result.vanished == ()
    assert result.live[0].rate is None


def test_the_same_number_of_another_kind_accounts_for_nothing(tmp_path: Path) -> None:
    place = site(tmp_path)
    adopted(place.bound, "4242", ResourceKind.VOLUME)
    result = reconcile(client_for([listed(4242)]), place.access)
    assert [view.kind for view in result.unattributable] == ["instance"]
    assert [(view.kind, view.vast_id) for view in result.vanished] == [("volume", 4242)]


def test_the_same_number_at_another_provider_accounts_for_nothing(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    root = place.bound.root
    with writer(root) as owner, committed(owner, place.bound.account) as db:
        bindings.bind(db, SECOND)
    adopted(replace(place.bound, account=SECOND), "4242", ResourceKind.INSTANCE)
    result = reconcile(client_for([listed(4242)]), place.access)
    assert [view.vast_id for view in result.unattributable] == [4242]
    assert result.vanished == ()
    with viewed(root) as db:
        assert len(recorded_all(db)) == 1


def test_a_record_for_something_the_account_no_longer_has_is_vanished(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    kept = completed(place, "4242")
    result = reconcile(client_for([]), place.access)
    assert [view.label for view in result.vanished] == [kept.target.label]
    with viewed(place.bound.root) as db:
        assert recorded_all(db) == (kept,)


def test_somebody_else_s_resources_are_left_entirely_alone(tmp_path: Path) -> None:
    place = site(tmp_path)
    result = reconcile(client_for([listed(1, THEIRS, 3)]), place.access)
    assert is_settled(result)
    assert result.live == ()
