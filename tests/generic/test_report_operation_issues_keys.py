#!/usr/bin/env python3
# Classify leftover host keys for the report issues with make pytest.
"""A leftover is named by its file; an instance appears only if a slot says so."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from pin_support import removing_instance

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.operation_issues import operation_issues
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.snapshots import ReportEvidence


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


def running_deletion(
    seen: ReportEvidence,
    *,
    identity: ResourceId | None = None,
    kind: ResourceKind | None = None,
) -> ReportEvidence:
    """Return the evidence as if its work were running, its deletions changed."""
    work = tuple(
        replace(
            item,
            liveness=Liveness.ACTIVE,
            work=replace(
                item.work,
                deletions=tuple(
                    replace(d, identity=identity or d.identity, kind=kind or d.kind)
                    for d in item.work.deletions
                ),
            ),
        )
        for item in seen.operations
    )
    return replace(seen, operations=work)


def test_running_work_deleting_exactly_that_instance_excuses_its_removal(
    tmp_path: Path,
) -> None:
    removing_instance(tmp_path)
    seen = observe(tmp_path)
    assert len(operation_issues(seen)) == 1
    assert operation_issues(running_deletion(seen)) == ()


@pytest.mark.parametrize(
    ("identity", "kind"),
    [(ResourceId("vast", "unrelated"), None), (None, ResourceKind.VOLUME)],
    ids=["another-instance", "another-kind"],
)
def test_other_running_work_never_hides_a_leftover_removing_slot(
    tmp_path: Path, identity: ResourceId | None, kind: ResourceKind | None
) -> None:
    removing_instance(tmp_path)
    seen = observe(tmp_path)
    (row,) = seen.inventory.slots
    (issue,) = operation_issues(running_deletion(seen, identity=identity, kind=kind))
    assert (issue.type, issue.ref) == (IssueType.ORPHANED_HOST_KEY, row.instance)
