#!/usr/bin/env python3
# Check active operations and the issues of stopped ones in one report.
"""Only a held lock is active; the same work, once abandoned, becomes an issue."""

from typing import TYPE_CHECKING

from common_report_support import report_of
from deletion_support import DISK
from observation_support import advance
from report_inventory_rows import batch, vol
from report_inventory_support import Script
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def listing() -> Script:
    """Script complete listings that show the rental's persisted volume."""
    disk = vol(DISK.identity.provider, DISK.identity.native_id)
    return Script("vast", ACCOUNT, batch(), batch(disk))


def test_active_work_shows_its_stage_and_targets_and_no_issue(
    installed_bound: Bound,
) -> None:
    root = installed_bound.root
    with writer(root) as owner:
        op_id = advance(owner, "instance_create")
        report = report_of(root, listing())
    (work,) = report.operations
    assert (work.op_id, work.provider, work.stage) == (op_id, "vast", "instance_create")
    assert [(t.kind, t.ref) for t in work.targets] == [
        (ResourceKind.VOLUME, DISK.identity)
    ]
    assert len(work.attempts) == 2
    assert report.issues == ()
    assert (report.status_exit, report.reconcile_exit) == (0, 0)


def test_the_same_work_after_its_owner_left_is_an_issue_not_active(
    installed_bound: Bound,
) -> None:
    root = installed_bound.root
    with writer(root) as owner:
        advance(owner, "instance_create")
    report = report_of(root, listing())
    assert report.operations == ()
    assert IssueType.UNRESOLVED_CREATION in [i.type for i in report.issues]
    assert (report.status_exit, report.reconcile_exit) == (0, 4)
