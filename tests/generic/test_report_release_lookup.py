#!/usr/bin/env python3
# Check that release evidence is read only for listed labels in the observed frame.
"""A release matches exact provider, kind and label; a changed frame refuses."""

from typing import TYPE_CHECKING

import pytest
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import released, seen_instance
from resource_fixtures import adopted
from state_support import ACCOUNT, SECOND

from compute_ops.core.reports.inventory_releases import released as looked_up
from compute_ops.core.reports.inventory_service import collect_inventory
from compute_ops.core.state.release_evidence import Release, ReleaseReason
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

INSTANCE = ResourceKind.INSTANCE


def test_only_listed_labels_of_bound_providers_are_matched(
    installed_bound: Bound,
) -> None:
    root = installed_bound.root
    first, second = released(root), released(root)
    mine = Script("vast", ACCOUNT, batch(seen_instance("5", first.label)))
    row = seen_instance("6", second.label, "another")
    theirs = Script("another", SECOND, batch(row))
    found = collect_inventory(root, (mine.source(), theirs.source()))
    (match,) = found.releases
    assert (match.provider, match.kind, match.label) == ("vast", INSTANCE, first.label)
    expected = Release(first.attempt_id, 3, ReleaseReason.SETTLEMENT)
    assert match.release == expected


def test_a_changed_frame_refuses_the_release_lookup(installed_bound: Bound) -> None:
    root = installed_bound.root
    old = released(root)
    script = Script("vast", ACCOUNT, batch(seen_instance("5", old.label)))
    found = collect_inventory(root, (script.source(),))
    adopted(installed_bound, "9", INSTANCE)
    with pytest.raises(StateError, match="changed"):
        looked_up(root, found.evidence, found.providers)
