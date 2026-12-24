#!/usr/bin/env python3
# Check that both reports name a returned instance once, in text and in JSON.
"""Real state and report pipeline; the provider's listing is scripted."""

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import seen_instance
from returned_adoption_support import release
from returned_scene_support import deleted_record, gone_record
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.report_output import (
    RenderOptions,
    ReportMode,
    render_report,
)
from compute_ops.core.reports.report_service import build_report
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from collections.abc import Callable

    from destroy_support import Site

    from compute_ops.core.reports.report_types import Report


def report_of(place: Site, *rows: tuple[str, str], complete: bool = True) -> Report:
    seen = tuple(seen_instance(native, label) for native, label in rows)
    script = Script("vast", ACCOUNT, batch(*seen, complete=complete))
    return build_report(place.bound.root, [script.source()], DEFAULT_TOOL_IDENTITY)


def rendered(report: Report, mode: ReportMode, *, as_json: bool) -> str:
    now = datetime(2030, 1, 1, tzinfo=UTC)
    options = RenderOptions(mode=mode, as_json=as_json, now=now)
    return render_report(report, options).text


@pytest.mark.parametrize("past", [deleted_record, gone_record])
@pytest.mark.parametrize("mode", [ReportMode.STATUS, ReportMode.RECONCILE])
def test_a_returned_instance_is_reported_once_with_its_ways_out(
    installed_site: Site, past: Callable[[Site], str], mode: ReportMode
) -> None:
    label = past(installed_site)
    report = report_of(installed_site, ("9", label))
    assert [issue.type for issue in report.issues] == [IssueType.RETURNED_INSTANCE]
    (issue,) = json.loads(rendered(report, mode, as_json=True))["issues"]
    assert (issue["type"], issue["qualified_id"]) == ("returned_instance", "vast:9")
    assert issue["command"]["argv"] == ["compute-ops", "destroy-instance", "vast:9"]
    assert "adopt --instance vast:9" in issue["action"]
    assert "may be billing" in issue["action"]
    text = rendered(report, mode, as_json=False)
    assert text.count("**returned_instance**") == 1
    assert "compute-ops destroy-instance vast:9" in text
    assert "adopt --instance vast:9" in text


def test_a_foreign_label_is_not_offered_for_keeping_as_it_is(
    installed_site: Site,
) -> None:
    deleted_record(installed_site)
    (issue,) = report_of(installed_site, ("9", "renamed")).issues
    assert "restore its tool label" in (issue.action or "")


def test_a_released_instance_stays_late_and_says_that_it_blocks(
    installed_site: Site,
) -> None:
    label = release(installed_site)
    (issue,) = report_of(installed_site, ("88", label)).issues
    assert issue.type is IssueType.LATE_RESOURCE
    assert "It blocks new rentals." in (issue.action or "")
    assert "destroy-instance vast:88" in (issue.action or "")


def test_an_incomplete_listing_asserts_no_return(installed_site: Site) -> None:
    label = deleted_record(installed_site)
    report = report_of(installed_site, ("9", label), complete=False)
    assert IssueType.RETURNED_INSTANCE not in [issue.type for issue in report.issues]
