#!/usr/bin/env python3
# Check issue commands, active work and billing coverage in the JSON report.
"""A command is derived from structure and keeps every argument opaque."""

import json
import shlex

from common_render_facts import NOW
from common_render_support import Parts, decoded, report

from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.report_billing_types import (
    BillingCoverage,
    BillingState,
)
from compute_ops.core.reports.report_operation_types import (
    OperationRow,
    OperationTarget,
)
from compute_ops.core.reports.report_output import (
    RenderOptions,
    ReportMode,
    render_report,
)
from compute_ops.core.tool_identity import ToolIdentity
from compute_ops.providers.base.identity import ResourceId, ResourceKind

TOOL = ToolIdentity(
    name="t",
    label_prefix="t",
    config_dir_name="t",
    state_dir_name="t",
    command_name="my tool",
)


def test_issue_command_keeps_an_opaque_id_as_one_argument() -> None:
    gone = Issue(
        IssueType.GONE_AFTER_DESTROY,
        provider="vast",
        kind=ResourceKind.VOLUME,
        ref=ResourceId("vast", "a b;$(x)'"),
    )
    failed = Issue(
        IssueType.DESTROY_FAILED,
        provider="vast",
        kind=ResourceKind.INSTANCE,
        ref=ResourceId("vast", "-7 x"),
    )
    advice = Issue(IssueType.INTERRUPTED_OPERATION, provider="vast", action="Look.")
    options = RenderOptions(
        mode=ReportMode.RECONCILE,
        as_json=True,
        now=NOW,
        tool=TOOL,
    )
    text = render_report(report(Parts(issues=(gone, failed, advice))), options).text
    found, destroy, plain = json.loads(text)["issues"]
    argv = ["my tool", "forget", "--volume", "vast:a b;$(x)'"]
    assert found["command"]["argv"] == argv
    assert shlex.split(found["command"]["shell"]) == argv
    expected = ["my tool", "destroy-instance", "vast:-7 x"]
    assert destroy["command"]["argv"] == expected
    assert "--yes" not in destroy["command"]["shell"]
    assert found["id"] == "a b;$(x)'"
    assert (plain["command"], plain["action"]) == (None, "Look.")


def test_operations_and_coverage_keep_unknown_null_and_none_zero() -> None:
    target = OperationTarget(ResourceKind.VOLUME, ResourceId("vast", "5"))
    op = OperationRow(
        op_id="op1",
        provider="vast",
        purpose="create",
        stage="booting",
        attempts=("a1",),
        targets=(target,),
    )
    billing = (
        BillingCoverage(provider="vast", state=BillingState.UNSUPPORTED, eligible=None),
        BillingCoverage(provider="x", state=BillingState.AVAILABLE, eligible=0),
    )
    found = decoded(report(Parts(operations=(op,), billing=billing)))
    (work,) = found["operations"]
    assert (work["id"], work["stage"], work["attempts"]) == ("op1", "booting", ["a1"])
    assert work["targets"] == [{"kind": "volume", "provider": "vast", "id": "5"}]
    states = [(c["state"], c["eligible"]) for c in found["billing_coverage"]]
    assert states == [("unsupported", None), ("available", 0)]
