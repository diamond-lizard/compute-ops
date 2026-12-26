#!/usr/bin/env python3
# Check the markdown sections for attention, failures, other resources and reach.
"""Sections appear only with content; commands are code spans, never prose."""

from dataclasses import replace
from shlex import join

from common_render_facts import link
from common_render_rows import foreign, instance_row
from common_render_support import Parts, report
from common_render_text_support import markdown, table_rows

from compute_ops.core.reports.inventory_results import Coverage, Reason
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.report_types import ForeignRows, ProviderProblem
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.verified_account import (
    RESTRICTED_KEY_WARNING,
    UNSEEN_INSTANCES_WARNING,
)


def test_issue_command_is_a_code_span_and_advice_stays_on_one_line() -> None:
    gone = Issue(
        IssueType.GONE_AFTER_DESTROY,
        provider="vast",
        kind=ResourceKind.INSTANCE,
        ref=ResourceId("vast", "a`b"),
        action="Advice for the operator.",
    )
    advice = Issue(IssueType.INTERRUPTED_OPERATION, action="Check\nthis")
    text = markdown(report(Parts(issues=(gone, advice))))
    argv = ("compute-ops", "forget", "--instance", "vast:a`b")
    lines = text.splitlines()
    at = lines.index("  - Advice for the operator.")
    assert lines[at + 1].startswith("  - ")
    assert lines[at + 1].endswith(f" `` {join(argv)} ``")
    assert RESTRICTED_KEY_WARNING not in text
    assert UNSEEN_INSTANCES_WARNING not in text
    assert "forget" not in lines[at]
    assert "  - Check\\nthis" in text.splitlines()
    assert "## Attention" not in markdown(report())


def test_failed_destroy_keeps_advice_and_command_on_separate_lines() -> None:
    failed = Issue(
        IssueType.DESTROY_FAILED,
        kind=ResourceKind.VOLUME,
        ref=ResourceId("vast", "5"),
        action="Budget spent.",
    )
    lines = markdown(report(Parts(issues=(failed,)))).splitlines()
    assert "  - Budget spent." in lines
    assert "  - Command: ` compute-ops destroy-volume vast:5 `" in lines


def test_partial_inventory_is_not_presented_as_an_empty_account() -> None:
    failed = ProviderProblem(
        provider="vast",
        kind=None,
        coverage=Coverage.FAILED,
        reason=Reason.PROVIDER_ERROR,
        cause=FailureCause.SERVER,
    )
    partial = markdown(report(Parts(errors=(failed,))))
    assert "- vast (all kinds): failed, provider_error, cause server" in partial
    assert "does not show absence" in partial
    assert "does not show absence" not in markdown(report())


def test_other_resources_are_counted_and_expanded_only_when_supplied() -> None:
    counted = ForeignRows("vast", 4, partial=True, rows=())
    assert "- vast: 4 other (partial count)" in markdown(
        report(Parts(other=(counted,)))
    )
    expanded = ForeignRows("vast", 1, partial=False, rows=(foreign(instance_row("9")),))
    (row,) = table_rows(markdown(report(Parts(other=(expanded,)))), "Other resources")
    assert (row["ID"], row["Label"]) == ("vast:9", "not-ours")


def test_reach_lists_pinned_commands_and_a_hint_only_when_unrecorded() -> None:
    pinned = replace(instance_row("1"), connection=link())
    open_row = replace(instance_row("2"), connection=link(pinned=False))
    text = markdown(report(Parts(resources=(pinned, open_row, instance_row("3")))))
    assert "- vast:1: ` ssh -p 22 root@h.example `" in text
    expected = "record it with ` compute-ops record-host-key vast:1 `"
    assert f"- vast:2: host key not recorded; {expected}" in text
    assert "vast:3:" not in text
    assert "## Reach" not in markdown(report(Parts(resources=(instance_row(),))))
