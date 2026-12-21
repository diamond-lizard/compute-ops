#!/usr/bin/env python3
# Classify a recorded target whose destruction budget was spent, by what is listed.
"""Gone after destroy and destroy failed differ only by the complete listing."""

from typing import TYPE_CHECKING

from handoff_support import exhausted
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import issues_for, seen_instance
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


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
    assert "does not prove a delete was sent" in (gone.action or "")
    assert gone.at == spent.authorized_at
    row = seen_instance(spent.identity.native_id)
    (failed,) = issues_for(tmp_path, Script("vast", ACCOUNT, batch(row)))
    assert (failed.type, failed.ref) == (IssueType.DESTROY_FAILED, spent.identity)
    assert (failed.remaining, failed.delete_id) == (0, spent.delete_id)
    assert (failed.kind, failed.at) == (INSTANCE, spent.authorized_at)
