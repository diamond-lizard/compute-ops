#!/usr/bin/env python3
# Check how manual destruction, absence and an in-flight delete show in a report.
"""A report explains a missing target only for exact running work, and never prunes."""

from typing import TYPE_CHECKING

import pytest
from report_support import client_for
from resource_fixtures import absent, adopted, destroyed, live
from state_fixtures import decided, viewed

from compute_ops.core.reconcile_types import describe, is_settled
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.deletions import Deletion
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_handoff import debit
from compute_ops.core.state.operations import begin
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.cost_report import entry_of
from compute_ops.providers.vast.reconcile import reconcile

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
    assert [view.ref for view in result.vanished] == [ResourceId("vast", "9")]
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


@pytest.mark.parametrize("native", ["07", "pod_east:12"])
def test_a_recorded_id_that_is_not_a_number_is_kept_whole_when_it_vanishes(
    installed_site: Site,
    native: str,
) -> None:
    place = installed_site
    item = adopted(place.bound, native, ResourceKind.VOLUME)
    result = reconcile(client_for([]), place.access)
    (gone,) = result.vanished
    assert (gone.kind, gone.ref, gone.label) == (
        ResourceKind.VOLUME,
        ResourceId("vast", native),
        item.target.label,
    )
    assert (gone.machine_id, gone.rate) == (None, None)
    assert entry_of(gone)["vast_id"] == native
    assert describe(gone).startswith(f"volume {native} (label ")
    assert result.unattributable == ()
    assert not is_settled(result)
    with viewed(place.bound.root) as db:
        assert recorded_all(db) == (item,)
