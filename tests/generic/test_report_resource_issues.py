#!/usr/bin/env python3
# Classify live tool-labelled rows against records, active creates and releases.
"""Ownership is the exact tool label; presence is the kind and qualified ID."""

from typing import TYPE_CHECKING

from installation_support import install
from operation_support import start
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import (
    OURS,
    THEIRS,
    issues_for,
    seen_instance,
    seen_volume,
    shape,
)
from resource_fixtures import adopted
from state_support import ACCOUNT, SECOND

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

UNRECORDED = IssueType.UNRECORDED_RESOURCE
INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME


def test_unrecorded_joins_by_kind_and_needs_the_exact_tool_label(
    installed_bound: Bound,
) -> None:
    adopted(installed_bound, "31", INSTANCE)
    script = Script(
        "vast",
        ACCOUNT,
        batch(
            seen_instance("31", OURS),
            seen_instance("32", THEIRS),
            seen_instance("33"),
            seen_instance("34", "compute_ops_not-an-attempt"),
        ),
        batch(seen_volume("31", OURS)),
    )
    (found,) = issues_for(installed_bound.root, script)
    assert (found.type, found.kind, found.ref) == (
        UNRECORDED,
        VOLUME,
        ResourceId("vast", "31"),
    )
    assert found.provider == "vast"
    assert (found.attempt_id, found.operation_id, found.delete_id) == (None,) * 3
    assert found.action


def test_an_unbound_provider_still_reports_a_live_unrecorded_resource(
    installed_bound: Bound,
) -> None:
    script = Script("another", SECOND, batch(seen_instance("5", OURS, "another")))
    found = issues_for(installed_bound.root, script)
    assert shape(found) == [(UNRECORDED, INSTANCE, ResourceId("another", "5"))]
    assert found[0].provider == "another"


def test_a_failed_provider_never_hides_another_providers_issue(
    installed_bound: Bound,
) -> None:
    adopted(installed_bound, "21", INSTANCE)
    error = ProviderCallError(ProviderFailure(FailureCause.SERVER), "unavailable")
    broken = Script("vast", ACCOUNT, error)
    other = Script("another", SECOND, batch(seen_instance("5", OURS, "another")))
    found = issues_for(installed_bound.root, broken, other)
    assert shape(found) == [(UNRECORDED, INSTANCE, ResourceId("another", "5"))]


def test_only_the_exact_active_create_explains_an_unrecorded_row(
    tmp_path: Path,
) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        label = start(owner).label
        mine = Script("vast", ACCOUNT, batch(seen_instance("77", label)))
        other_kind = Script("vast", ACCOUNT, batch(), batch(seen_volume("77", label)))
        assert issues_for(tmp_path, mine) == ()
        found = issues_for(tmp_path, other_kind)
        assert shape(found) == [(UNRECORDED, VOLUME, ResourceId("vast", "77"))]
    after = Script("vast", ACCOUNT, batch(seen_instance("77", label)))
    assert shape(issues_for(tmp_path, after)) == [
        (UNRECORDED, INSTANCE, ResourceId("vast", "77"))
    ]
