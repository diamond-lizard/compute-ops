#!/usr/bin/env python3
# Separate refused and unclear creation attempts in report issues with make pytest.
"""Only an unsettled attempt is unresolved; a proven refusal never is."""

from typing import TYPE_CHECKING

from operation_support import start, update
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.operation_issues import operation_issues
from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.locks import writer
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.snapshots import observe

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_a_rate_refusal_awaiting_retry_is_interrupted_not_unresolved(
    installed_bound: Bound,
) -> None:
    root = installed_bound.root
    with writer(root) as owner:
        attempt = start(owner)
        with update(owner) as db:
            reject(db, ACCOUNT, attempt.attempt_id, Rejection.RATE_LIMIT, 2)
    (issue,) = operation_issues(observe(root))
    assert issue.type is IssueType.INTERRUPTED_OPERATION
    assert (issue.operation_id, issue.stage) == (attempt.op_id, "retry_wait")


def test_a_proven_refusal_leaves_nothing_to_resolve(installed_bound: Bound) -> None:
    root = installed_bound.root
    with writer(root) as owner:
        attempt = start(owner)
        with update(owner) as db:
            reject(db, ACCOUNT, attempt.attempt_id, Rejection.REFUSED, 2)
    assert operation_issues(observe(root)) == ()


def test_an_unclear_reply_is_unresolved_without_an_id(installed_bound: Bound) -> None:
    root = installed_bound.root
    with writer(root) as owner:
        attempt = start(owner)
        with update(owner) as db:
            mark_unclear(db, ACCOUNT, attempt.attempt_id, 2)
    (issue,) = operation_issues(observe(root))
    assert issue.type is IssueType.UNRESOLVED_CREATION
    assert (issue.attempt_id, issue.ref, issue.stage) == (
        attempt.attempt_id,
        None,
        "lookup",
    )
