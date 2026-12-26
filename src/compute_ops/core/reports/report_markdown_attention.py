#!/usr/bin/env python3
# Render the sections that need an operator's eye: failures, issues and active work.
"""Every dynamic string is made line-safe; commands are code spans, never prose."""

from shlex import join
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.markdown_table import markdown_table
from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.report_issue_command import issue_command
from compute_ops.core.reports.report_text import code, line_safe, safe_row
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.verified_account import (
    RESTRICTED_KEY_WARNING,
    UNPROVEN_KEY,
)

if TYPE_CHECKING:
    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.reports.report_types import Report
    from compute_ops.core.tool_identity import ToolIdentity

STALE = "Command to discard the stale record:"


def problems_section(report: Report) -> str:
    """List each inventory failure by classification, partial ones included."""
    lines = []
    for p in report.provider_errors:
        scope = "all kinds" if p.kind is None else p.kind.value
        facts = [p.coverage, p.reason, None if p.cause is None else f"cause {p.cause}"]
        shown = ", ".join(line_safe(f) for f in facts if f is not None)
        lines.append(f"- {line_safe(p.provider)} ({scope}): {shown}")
        if p.cause == FailureCause.OWNER_PROOF_UNAVAILABLE:
            lines.append(f"  - {UNPROVEN_KEY}.")
    return "## Provider errors\n\n" + "\n".join(lines) if lines else ""


def _issue(issue: Issue, tool: ToolIdentity) -> str:
    ref = issue.ref
    facts = (
        ("kind", issue.kind),
        ("id", None if ref is None else qualified(ref)),
        ("provider", issue.provider if ref is None else None),
        ("attempt", issue.attempt_id),
        ("operation", issue.operation_id),
        ("stage", issue.stage),
        ("remaining", issue.remaining),
        ("at", issue.at),
        ("label", issue.label),
        ("pin", issue.pin_name),
        ("delete", issue.delete_id),
    )
    shown = ", ".join(f"{k} {line_safe(v)}" for k, v in facts if v is not None)
    lines = [f"- **{issue.type.value}**: {shown}"]
    argv = issue_command(issue, tool)
    stale = issue.type is IssueType.GONE_AFTER_DESTROY
    discards = argv is not None and "forget" in argv
    if issue.action is not None:
        lines.append(f"  - {line_safe(issue.action)}")
    if argv is not None:
        lines.append(f"  - {STALE if discards else 'Command:'} {code(join(argv))}")
    if stale and issue.kind is ResourceKind.VOLUME:
        lines.append(f"  - {RESTRICTED_KEY_WARNING}")
    return "\n".join(lines)


def attention_section(report: Report, tool: ToolIdentity) -> str:
    """List every issue with its recommended action."""
    lines = [_issue(issue, tool) for issue in report.issues]
    return "## Attention\n\n" + "\n".join(lines) if lines else ""


def operations_section(report: Report) -> str:
    """Show active work with its recorded stage and known targets."""
    rows = [
        safe_row(
            op.op_id,
            op.provider,
            op.purpose,
            op.stage,
            ", ".join(op.attempts),
            ", ".join(f"{t.kind.value} {qualified(t.ref)}" for t in op.targets),
        )
        for op in report.operations
    ]
    headers = ("Operation", "Provider", "Purpose", "Stage", "Attempts", "Targets")
    return "## Active work\n\n" + markdown_table(headers, rows) if rows else ""
