#!/usr/bin/env python3
# Classify a recorded target whose destruction budget was spent, by what is listed.
"""Gone after destroy and destroy failed differ only by the complete listing."""

from shlex import split
from typing import TYPE_CHECKING

from handoff_support import exhausted
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import delete_in_flight, issues_for, seen_instance
from resource_fixtures import adopted
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

INSTANCE = ResourceKind.INSTANCE


def test_an_exhausted_destroy_is_gone_or_failed_by_the_listing(tmp_path: Path) -> None:
    spent = exhausted(tmp_path)
    (gone,) = issues_for(tmp_path, Script("vast", ACCOUNT, batch()))
    assert (gone.type, gone.kind, gone.ref) == (
        IssueType.GONE_AFTER_DESTROY,
        INSTANCE,
        spent.identity,
    )
    assert (gone.operation_id, gone.delete_id) == (spent.op_id, spent.delete_id)
    command = f"forget --instance vast:{spent.identity.native_id}"
    assert command in (gone.action or "")
    assert gone.at == spent.authorized_at
    row = seen_instance(spent.identity.native_id)
    (failed,) = issues_for(tmp_path, Script("vast", ACCOUNT, batch(row)))
    assert (failed.type, failed.ref) == (IssueType.DESTROY_FAILED, spent.identity)
    assert (failed.remaining, failed.delete_id) == (0, spent.delete_id)
    assert (failed.kind, failed.at) == (INSTANCE, spent.authorized_at)


def test_forget_action_keeps_an_opaque_selector_as_one_argument(
    installed_bound: Bound,
) -> None:
    native = "device name; other"
    item = adopted(installed_bound, native, INSTANCE)
    root = installed_bound.root
    with writer(root) as owner:
        delete_in_flight(owner, installed_bound, item)
    (gone,) = issues_for(root, Script("vast", ACCOUNT, batch()))
    assert gone.action is not None
    action = gone.action.partition("with: ")[2]
    assert split(action) == ["forget", "--instance", f"vast:{native}"]
