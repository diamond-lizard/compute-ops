#!/usr/bin/env python3
# Classify stopped destruction and cleanup for the report issues with make pytest.
"""A consumed try with no live owner is uncertain; a pending one is interrupted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from deletion_support import LIVE
from observation_support import only
from operation_support import destroy
from report_operation_issue_support import stopped, two_pending

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.operation_issues import operation_issues
from compute_ops.core.state.locks import writer
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def test_an_unowned_in_flight_try_is_an_uncertain_destruction(
    tmp_path: Path,
) -> None:
    seen = stopped(tmp_path, "cleanup_instance")
    (spent,) = only(tmp_path).work.deletions
    found = [i for i in operation_issues(seen) if i.type is IssueType.DESTROY_UNCERTAIN]
    (issue,) = found
    assert (issue.kind, issue.ref) == (LIVE.kind, LIVE.identity)
    assert (issue.delete_id, issue.remaining) == (spent.delete_id, spent.remaining)
    assert issue.operation_id == spent.op_id


def test_remaining_cleanup_after_a_settled_delete_is_interrupted(
    tmp_path: Path,
) -> None:
    (issue,) = operation_issues(stopped(tmp_path, "cleanup_volume"))
    assert issue.type is IssueType.INTERRUPTED_OPERATION
    assert issue.stage == "cleanup_volume"


def test_an_unstarted_pending_deletion_reports_its_authority(
    installed_bound: Bound,
) -> None:
    root = installed_bound.root
    with writer(root) as owner:
        intent = destroy(owner)
    (issue,) = operation_issues(observe(root))
    assert issue.type is IssueType.INTERRUPTED_OPERATION
    assert (issue.kind, issue.ref) == (LIVE.kind, LIVE.identity)
    assert (issue.delete_id, issue.remaining) == (intent.delete_id, intent.remaining)
    assert issue.at == intent.authorized_at


@pytest.mark.parametrize(
    ("stage", "kind"),
    [
        ("cleanup_instance", ResourceKind.INSTANCE),
        ("cleanup_volume", ResourceKind.VOLUME),
    ],
)
def test_two_pending_deletions_follow_the_cleanup_stage(
    tmp_path: Path, stage: str, kind: ResourceKind
) -> None:
    seen = two_pending(stopped(tmp_path, "cleanup_volume"), stage)
    (item,) = seen.operations
    stamped = {
        d.kind: replace(d, authorized_at=100 + n)
        for n, d in enumerate(item.work.deletions)
    }
    work = replace(item.work, deletions=tuple(stamped.values()))
    (issue,) = operation_issues(replace(seen, operations=(replace(item, work=work),)))
    assert issue.type is IssueType.INTERRUPTED_OPERATION
    assert issue.kind is kind
    chosen = stamped[kind]
    assert (issue.delete_id, issue.at) == (chosen.delete_id, chosen.authorized_at)


def test_two_pending_deletions_under_a_generic_stage_name_no_target(
    tmp_path: Path,
) -> None:
    seen = two_pending(stopped(tmp_path, "cleanup_volume"), "deletion")
    (issue,) = operation_issues(seen)
    assert issue.type is IssueType.INTERRUPTED_OPERATION
    assert (issue.kind, issue.ref, issue.delete_id, issue.at) == (None,) * 4
