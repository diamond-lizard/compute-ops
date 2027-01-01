#!/usr/bin/env python3
# Render every issue type in both reports and both formats.
"""The list comes from the type itself, so a new type is covered too."""

import json
from typing import TYPE_CHECKING

import pytest
from common_render_support import Parts, render, report

from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.report_output import ReportMode
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import Report

EXITS = {ReportMode.STATUS: 0, ReportMode.RECONCILE: 4}


def _check(found: Report, mode: ReportMode, kind: str, named: str) -> None:
    structured = render(found, mode)
    (issue,) = json.loads(structured.text)["issues"]
    assert issue["type"] == kind
    text = render(found, mode, as_json=False)
    assert text.text.startswith(f"# {mode.value.title()} report")
    assert f"- **{kind}**: " in text.text
    assert named in text.text
    assert (structured.exit_code, text.exit_code) == (EXITS[mode], EXITS[mode])


@pytest.mark.parametrize("kind", list(IssueType))
def test_each_type_appears_with_a_known_and_an_unknown_id(kind: IssueType) -> None:
    known = Issue(
        kind,
        provider="vast",
        kind=ResourceKind.INSTANCE,
        ref=ResourceId("vast", "7"),
    )
    unknown = Issue(kind, provider="vast")
    for issue, named in ((known, "id vast:7"), (unknown, "provider vast")):
        found = report(Parts(issues=(issue,)))
        for mode in EXITS:
            _check(found, mode, kind.value, named)


@pytest.mark.parametrize("mode", list(EXITS))
def test_a_report_without_issues_is_empty_and_succeeds(mode: ReportMode) -> None:
    structured = render(report(), mode)
    assert json.loads(structured.text)["issues"] == []
    text = render(report(), mode, as_json=False)
    assert "## Attention" not in text.text
    assert (structured.exit_code, text.exit_code) == (0, 0)
