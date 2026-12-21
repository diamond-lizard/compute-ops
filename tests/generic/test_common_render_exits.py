#!/usr/bin/env python3
# Check the shared exit rules and the separation of warnings from stdout.
"""Status and reconcile differ only in how issues alone are treated."""

import json

import pytest
from common_render_facts import NOW
from common_render_rows import instance_row, unrecorded, volume_row
from common_render_support import Parts, decoded, render, report

from compute_ops.core.reports.inventory_results import Coverage, Reason
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.report_output import (
    RenderOptions,
    ReportMode,
    render_report,
)
from compute_ops.core.reports.report_types import ProviderProblem
from compute_ops.providers.base.provider_failures import FailureCause

STATUS, RECONCILE = ReportMode.STATUS, ReportMode.RECONCILE
ISSUE = Issue(IssueType.INTERRUPTED_OPERATION, provider="vast")
FAILED = ProviderProblem(
    provider="vast",
    kind=None,
    coverage=Coverage.FAILED,
    reason=Reason.PROVIDER_ERROR,
    cause=FailureCause.SERVER,
)


@pytest.mark.parametrize("as_json", [True, False])
@pytest.mark.parametrize(
    ("mode", "issues", "errors", "expected"),
    [
        (STATUS, (), (), 0),
        (STATUS, (ISSUE,), (), 0),
        (RECONCILE, (), (), 0),
        (RECONCILE, (ISSUE,), (), 4),
        (STATUS, (), (FAILED,), 3),
        (STATUS, (ISSUE,), (FAILED,), 3),
        (RECONCILE, (), (FAILED,), 3),
        (RECONCILE, (ISSUE,), (FAILED,), 3),
    ],
)
def test_exit_codes_follow_the_shared_rules(
    mode: ReportMode,
    issues: tuple[Issue, ...],
    errors: tuple[ProviderProblem, ...],
    expected: int,
    *,
    as_json: bool,
) -> None:
    found = report(Parts(issues=issues, errors=errors))
    assert render(found, mode, as_json=as_json).exit_code == expected


def test_empty_complete_report_differs_from_a_partial_one() -> None:
    empty, partial = decoded(report()), decoded(report(Parts(errors=(FAILED,))))
    for section in ("resources", "other_resources", "operations", "issues"):
        assert empty[section] == partial[section] == []
    assert empty["provider_errors"] == []
    assert partial["provider_errors"] == [
        {
            "provider": "vast",
            "kind": None,
            "coverage": "failed",
            "reason": "provider_error",
            "cause": "server",
        }
    ]


def test_warning_goes_to_the_sink_once_and_never_into_stdout() -> None:
    sink: list[str] = []
    rows = (unrecorded(instance_row("1")), unrecorded(volume_row("2")))
    options = RenderOptions(
        mode=STATUS,
        as_json=True,
        now=NOW,
        diagnostics=sink.append,
    )
    rendered = render_report(report(Parts(resources=rows)), options)
    assert len(sink) == 1
    assert "/state" in sink[0]
    assert "warning" not in rendered.text
    assert len(json.loads(rendered.text)["resources"]) == 2
    render_report(report(Parts(resources=(instance_row(),))), options)
    assert len(sink) == 1
