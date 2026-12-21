#!/usr/bin/env python3
# Check how a rendered report treats settled, verified-absent and opaque records.
"""A record is shown as missing only when a complete listing proves it, never pruned."""

import json
from typing import TYPE_CHECKING

import pytest
from common_render_support import render
from common_report_support import report_of
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import delete_in_flight
from report_support import tree_state
from resource_fixtures import absent, adopted, destroyed, live
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.report_output import ReportMode
from compute_ops.core.state.locks import writer
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME
GONE = IssueType.UNEXPECTED_DISAPPEARANCE


def empty() -> Script:
    """Script a verified account whose complete listings show nothing."""
    return Script("vast", ACCOUNT, batch(), batch())


def test_a_settled_manual_deletion_leaves_nothing_to_report(
    installed_bound: Bound,
) -> None:
    destroyed(installed_bound, live(adopted(installed_bound, "9", VOLUME)))
    found = report_of(installed_bound.root, empty())
    assert (found.issues, found.resources) == ((), ())
    assert (found.status_exit, found.reconcile_exit) == (0, 0)


@pytest.mark.parametrize("kind", [INSTANCE, VOLUME])
def test_a_verified_absence_keeps_the_record_and_the_report_still_shows_it(
    installed_bound: Bound, kind: ResourceKind
) -> None:
    root = installed_bound.root
    item = adopted(installed_bound, "9", kind)
    absent(installed_bound, live(item))
    before = tree_state(root)
    (found,) = report_of(root, empty()).issues
    assert (found.type, found.kind, found.ref) == (GONE, kind, item.target.identity)
    assert observe(root).inventory.resources == (item,)
    assert tree_state(root) == before


def test_a_target_missing_during_its_own_running_delete_is_not_vanished(
    installed_bound: Bound,
) -> None:
    root = installed_bound.root
    item = adopted(installed_bound, "9", VOLUME)
    with writer(root) as owner:
        delete_in_flight(owner, installed_bound, item)
        found = report_of(root, empty())
    assert found.issues == ()
    assert [work.stage for work in found.operations] == ["deletion"]
    assert found.reconcile_exit == 0


@pytest.mark.parametrize("kind", [INSTANCE, VOLUME])
@pytest.mark.parametrize("native", ["07", "pod_east:12"])
def test_a_recorded_id_that_is_not_a_number_is_kept_whole_when_it_vanishes(
    installed_bound: Bound, kind: ResourceKind, native: str
) -> None:
    root = installed_bound.root
    item = adopted(installed_bound, native, kind)
    found = report_of(root, empty())
    (issue,) = found.issues
    assert (issue.type, issue.kind) == (GONE, kind)
    assert issue.ref == ResourceId("vast", native)
    shown = render(found, ReportMode.RECONCILE)
    assert shown.exit_code == 4
    assert json.loads(shown.text)["issues"][0]["id"] == native
    assert observe(root).inventory.resources == (item,)
