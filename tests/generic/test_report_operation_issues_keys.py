#!/usr/bin/env python3
# Classify leftover host keys for the report issues with make pytest.
"""A leftover is named by its file; an instance appears only if a slot says so."""

from typing import TYPE_CHECKING

from installation_support import install
from pin_support import removing_instance

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.operation_issues import operation_issues
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


def test_unreserved_and_malformed_names_are_orphans_without_refs(
    tmp_path: Path,
) -> None:
    install(tmp_path)
    (tmp_path / "active" / "known-hosts" / "stray.txt").touch(mode=0o600)
    found = operation_issues(observe(tmp_path))
    assert [(i.type, i.provider, i.kind, i.ref, i.pin_name) for i in found] == [
        (IssueType.ORPHANED_HOST_KEY, None, None, None, slot_name(1)),
        (IssueType.ORPHANED_HOST_KEY, None, None, None, "stray.txt"),
    ]


def test_a_leftover_removing_slot_names_its_instance(tmp_path: Path) -> None:
    removing_instance(tmp_path)
    seen = observe(tmp_path)
    (row,) = seen.inventory.slots
    (issue,) = operation_issues(seen)
    assert issue.type is IssueType.ORPHANED_HOST_KEY
    assert (issue.provider, issue.kind) == (
        row.instance.provider,
        ResourceKind.INSTANCE,
    )
    assert (issue.ref, issue.pin_name) == (row.instance, slot_name(row.slot))
