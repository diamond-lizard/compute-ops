#!/usr/bin/env python3
# Check what a report says about API keys which may not show every instance.
"""One section names each such provider; only a gone volume keeps its own line."""

import pytest
from common_render_support import Parts, render, report
from common_render_text_support import markdown

from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.report_output import ReportMode
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import (
    RESTRICTED_KEY_WARNING,
    UNSEEN_INSTANCES_WARNING,
)


@pytest.mark.parametrize("mode", ReportMode)
def test_each_unsighted_provider_is_named_once_even_with_nothing_to_report(
    mode: ReportMode,
) -> None:
    found = report(Parts(unsighted=("vast", "another")))
    text = render(found, mode, as_json=False).text
    lines = text.splitlines()
    assert lines.count(f"- vast: {UNSEEN_INSTANCES_WARNING}") == 1
    assert lines.count(f"- another: {UNSEEN_INSTANCES_WARNING}") == 1
    assert text.count(UNSEEN_INSTANCES_WARNING) == 2


def test_the_section_stands_before_the_issues_and_only_when_needed() -> None:
    issues = (Issue(IssueType.INTERRUPTED_OPERATION),)
    text = markdown(report(Parts(issues=issues, unsighted=("vast",))))
    assert text.index(UNSEEN_INSTANCES_WARNING) < text.index("## Attention")
    assert UNSEEN_INSTANCES_WARNING not in markdown(report(Parts(issues=issues)))


@pytest.mark.parametrize(
    ("kind", "warned"),
    [(ResourceKind.VOLUME, 1), (ResourceKind.INSTANCE, 0), (None, 0)],
)
def test_only_a_gone_volume_warns_beside_its_issue(
    kind: ResourceKind | None, warned: int
) -> None:
    gone = Issue(IssueType.GONE_AFTER_DESTROY, kind=kind)
    text = markdown(report(Parts(issues=(gone,))))
    assert text.count(RESTRICTED_KEY_WARNING) == warned
    assert UNSEEN_INSTANCES_WARNING not in text


def test_the_json_report_is_the_same_with_an_unsighted_key() -> None:
    plain, named = render(report()), render(report(Parts(unsighted=("vast",))))
    assert named.text == plain.text
