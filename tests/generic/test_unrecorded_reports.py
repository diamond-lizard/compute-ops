#!/usr/bin/env python3
# Check what both reports say about instances and volumes that stop or do not.
"""Real state and report pipeline; the provider's listings are scripted."""

from typing import TYPE_CHECKING

from destroy_records import instance
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import seen_instance, seen_volume
from state_support import ACCOUNT
from unrecorded_support import STRAY

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.report_service import build_report
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.reports.report_types import Report


def report_of(place: Site, script: Script) -> Report:
    return build_report(place.bound.root, [script.source()], DEFAULT_TOOL_IDENTITY)


def test_only_an_unrecorded_instance_is_said_to_block(installed_site: Site) -> None:
    script = Script(
        "vast",
        ACCOUNT,
        batch(seen_instance("88", STRAY)),
        batch(seen_volume("11", STRAY), complete=False),
    )
    found = report_of(installed_site, script).issues
    actions = {
        issue.kind: issue.action or ""
        for issue in found
        if issue.type is IssueType.UNRECORDED_RESOURCE
    }
    machine = actions[ResourceKind.INSTANCE]
    assert "It blocks new rentals." in machine
    assert "destroy-instance vast:88" in machine
    assert "adopt --instance vast:88" in machine
    assert "block" not in actions[ResourceKind.VOLUME]


def test_an_unlisted_unseen_instance_names_both_commands(installed_site: Site) -> None:
    instance(installed_site, unseen=True)
    script = Script("vast", ACCOUNT, batch())
    found = report_of(installed_site, script).issues
    (issue,) = [i for i in found if i.type is IssueType.UNSEEN_INSTANCE]
    assert "destroy-instance vast:9" in (issue.action or "")
    assert "forget --instance vast:9" in (issue.action or "")
