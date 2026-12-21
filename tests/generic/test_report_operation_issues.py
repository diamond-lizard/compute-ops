#!/usr/bin/env python3
# Classify stopped creation, readiness and interrupted work with make pytest.
"""Local evidence alone yields these issues; running or unknown work yields none."""

from typing import TYPE_CHECKING

import pytest
from observation_support import advance
from report_operation_issue_support import seen_as, stopped, with_candidate
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.operation_issues import operation_issues
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

OPEN = (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR)


@pytest.mark.parametrize(
    ("stage", "kind"),
    [
        ("volume_create", ResourceKind.VOLUME),
        ("instance_create", ResourceKind.INSTANCE),
    ],
)
def test_a_stopped_creation_is_unresolved_without_an_invented_id(
    tmp_path: Path, stage: str, kind: ResourceKind
) -> None:
    seen = stopped(tmp_path, stage)
    (item,) = seen.operations
    (attempt,) = [a for a in item.work.attempts if a.status in OPEN]
    (issue,) = operation_issues(seen)
    assert issue.type is IssueType.UNRESOLVED_CREATION
    assert (issue.provider, issue.kind, issue.ref) == (ACCOUNT.provider, kind, None)
    assert issue.attempt_id == attempt.attempt_id
    assert (issue.operation_id, issue.stage) == (item.work.outcome.op_id, stage)


def test_a_known_candidate_is_preserved(tmp_path: Path) -> None:
    seen = with_candidate(stopped(tmp_path, "instance_create"), "77")
    (issue,) = operation_issues(seen)
    assert issue.ref == ResourceId(ACCOUNT.provider, "77")


def test_running_work_is_not_reported(installed_bound: Bound) -> None:
    root = installed_bound.root
    with writer(root) as owner:
        advance(owner, "instance_create")
        assert operation_issues(observe(root)) == ()


@pytest.mark.parametrize("liveness", [Liveness.ACTIVE, Liveness.UNKNOWN])
def test_unprobed_liveness_is_never_read_as_inactive(
    tmp_path: Path, liveness: Liveness
) -> None:
    seen = stopped(tmp_path, "instance_create")
    assert operation_issues(seen_as(seen, liveness)) == ()


@pytest.mark.parametrize("stage", ["ssh", "mount"])
def test_a_confirmed_instance_without_startup_evidence_is_incomplete(
    tmp_path: Path, stage: str
) -> None:
    seen = stopped(tmp_path, stage)
    (item,) = seen.operations
    (issue,) = operation_issues(seen)
    assert issue.type is IssueType.INCOMPLETE_READINESS
    assert item.work.startup is not None
    assert issue.ref == item.work.startup.instance
    assert issue.kind is ResourceKind.INSTANCE
    assert issue.attempt_id == item.work.startup.attempt_id
    assert (issue.operation_id, issue.stage) == (item.work.outcome.op_id, stage)


def test_unfinished_work_without_a_specific_issue_is_interrupted(
    tmp_path: Path,
) -> None:
    seen = stopped(tmp_path, "completion")
    (item,) = seen.operations
    (issue,) = operation_issues(seen)
    assert issue.type is IssueType.INTERRUPTED_OPERATION
    assert (issue.operation_id, issue.stage) == (item.work.outcome.op_id, "completion")
    assert (issue.ref, issue.remaining, issue.delete_id) == (None, None, None)


def test_finished_work_reports_nothing(tmp_path: Path) -> None:
    assert operation_issues(stopped(tmp_path, "successful")) == ()
