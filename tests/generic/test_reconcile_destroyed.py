#!/usr/bin/env python3
# Check how manual destruction, absence and an in-flight delete show in a report.
"""A report explains a missing target only for exact running work, and never prunes."""

from typing import TYPE_CHECKING

from report_support import client_for
from resource_fixtures import absent, adopted, destroyed, live
from state_fixtures import decided, viewed

from vast_engine.identity import ResourceKind
from vast_engine.reconcile import reconcile
from vast_engine.reconcile_types import is_settled
from vast_engine.state.delete_intent import Consent
from vast_engine.state.deletion_types import DeleteBudget
from vast_engine.state.deletions import Deletion
from vast_engine.state.locks import writer
from vast_engine.state.operation_handoff import debit
from vast_engine.state.operations import begin
from vast_engine.state.resource_inventory import recorded_all

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_a_settled_manual_deletion_leaves_nothing_to_report(
    installed_site: Site,
) -> None:
    place = installed_site
    destroyed(place.bound, live(adopted(place.bound, "9", ResourceKind.VOLUME)))
    assert is_settled(reconcile(client_for([]), place.access))


def test_a_verified_absence_keeps_the_record_and_the_report_still_shows_it(
    installed_site: Site,
) -> None:
    place = installed_site
    item = adopted(place.bound, "9", ResourceKind.VOLUME)
    absent(place.bound, live(item))
    result = reconcile(client_for([]), place.access)
    assert [view.vast_id for view in result.vanished] == [9]
    with viewed(place.bound.root) as db:
        assert recorded_all(db) == (item,)


def test_a_target_missing_during_its_own_running_delete_is_not_vanished(
    installed_site: Site,
) -> None:
    place = installed_site
    account = place.bound.account
    target = live(adopted(place.bound, "9", ResourceKind.VOLUME))
    with writer(place.bound.root) as owner:
        consent = Consent(target, DeleteBudget(1, 30), confirmed=True)
        intent = begin(owner, decided(owner, account, 10), consent)
        assert isinstance(intent, Deletion)
        debit(owner, decided(owner, account, 11), intent, target)
        result = reconcile(client_for([]), place.access)
    assert result.vanished == ()
    assert [w.stage for w in result.active] == ["deletion"]
    assert is_settled(result)
