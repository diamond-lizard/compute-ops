#!/usr/bin/env python3
# Check that absence needs a complete listing and how exits take precedence.
"""Issues alone give 4 only for reconcile; an incomplete inventory always gives 3."""

from typing import TYPE_CHECKING

from common_report_support import report_of, seen
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from restore_preflight_support import active_database, damage
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

SLOT = "UPDATE resource SET slot = {} WHERE native_id = '{}'"

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_absence_needs_a_complete_listing_and_exits_by_precedence(
    installed_bound: Bound,
) -> None:
    adopted(installed_bound, "0021", ResourceKind.INSTANCE)
    complete = Script("vast", ACCOUNT, batch(), batch())
    partial = Script("vast", ACCOUNT, batch(complete=False), batch())
    settled = report_of(installed_bound.root, complete)
    unproven = report_of(installed_bound.root, partial)
    assert [i.type for i in settled.issues] == [IssueType.UNEXPECTED_DISAPPEARANCE]
    assert settled.resources == ()
    assert settled.other_resources[0].count == 0
    assert (settled.status_exit, settled.reconcile_exit) == (0, 4)
    assert unproven.issues == ()
    assert (unproven.status_exit, unproven.reconcile_exit) == (3, 3)


def test_one_contradiction_alone_is_a_difference_on_a_complete_inventory(
    installed_bound: Bound,
) -> None:
    root = installed_bound.root
    kept = [adopted(installed_bound, n, ResourceKind.INSTANCE) for n in ("9", "12")]
    rows = [seen(item.target.identity.native_id, item.target.label) for item in kept]
    listing = Script("vast", ACCOUNT, batch(*rows), batch())
    healthy = report_of(root, listing)
    assert healthy.issues == ()
    assert (healthy.status_exit, healthy.reconcile_exit) == (0, 0)
    # Records 9 and 12 hold slots 1 and 2; give each the other's.
    for slot, native in ((99, "9"), (1, "12"), (2, "9")):
        damage(active_database(root), SLOT.format(slot, native))
    said = report_of(root, listing)
    assert [i.type for i in said.issues] == [IssueType.CONTRADICTORY_RECORDS]
    assert (said.status_exit, said.reconcile_exit) == (0, 4)
