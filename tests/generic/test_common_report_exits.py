#!/usr/bin/env python3
# Check that absence needs a complete listing and how exits take precedence.
"""Issues alone give 4 only for reconcile; an incomplete inventory always gives 3."""

from typing import TYPE_CHECKING

from common_report_support import report_of
from report_inventory_rows import batch
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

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
