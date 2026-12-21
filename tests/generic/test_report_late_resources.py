#!/usr/bin/env python3
# Report resources that appear under a label the operator explicitly released.
"""Late means exact release evidence for provider, kind and label, not a gap."""

from typing import TYPE_CHECKING

import pytest
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import issues_for, released, seen_instance, seen_volume, shape
from resource_fixtures import adopted
from state_support import ACCOUNT, SECOND

from compute_ops.core.reports.issues import IssueType
from compute_ops.providers.base.identity import ResourceId, ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

LATE, UNRECORDED = IssueType.LATE_RESOURCE, IssueType.UNRECORDED_RESOURCE
INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME


@pytest.mark.parametrize("recorded", [False, True])
def test_a_released_label_is_late_whether_or_not_it_is_recorded(
    installed_bound: Bound, *, recorded: bool
) -> None:
    old = released(installed_bound.root)
    if recorded:
        adopted(installed_bound, "88", INSTANCE)
    near = old.label[:-1] + ("0" if old.label[-1] != "0" else "1")
    script = Script(
        "vast",
        ACCOUNT,
        batch(seen_instance("88", old.label), seen_instance("90", near)),
        batch(seen_volume("88", old.label)),
    )
    row = seen_instance("5", old.label, "another")
    elsewhere = Script("another", SECOND, batch(row))
    found = issues_for(installed_bound.root, script, elsewhere)
    assert shape(found) == [
        (LATE, INSTANCE, ResourceId("vast", "88")),
        (UNRECORDED, INSTANCE, ResourceId("vast", "90")),
        (UNRECORDED, VOLUME, ResourceId("vast", "88")),
        (UNRECORDED, INSTANCE, ResourceId("another", "5")),
    ]
    late = found[0]
    assert (late.provider, late.attempt_id, late.at) == ("vast", old.attempt_id, 3)
    assert late.label == old.label
    assert "settlement" in (late.action or "")
