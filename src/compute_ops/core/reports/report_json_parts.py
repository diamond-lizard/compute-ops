#!/usr/bin/env python3
# Build the JSON objects for work, issues, provider errors and billing coverage.
"""Faults carry only their classification; an issue's command is derived, not parsed."""

from shlex import join
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_issue_command import issue_command
from compute_ops.core.reports.report_json_charges import window_object

if TYPE_CHECKING:
    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.reports.report_billing_types import BillingCoverage
    from compute_ops.core.reports.report_operation_types import OperationRow
    from compute_ops.core.reports.report_types import ProviderProblem
    from compute_ops.core.tool_identity import ToolIdentity


def _text(item: object) -> str | None:
    return None if item is None else str(item)


def operation_object(op: OperationRow) -> dict[str, object]:
    """Return one active operation with its recorded stage and known targets."""
    targets = [
        {"kind": t.kind.value, "provider": t.ref.provider, "id": t.ref.native_id}
        for t in op.targets
    ]
    return {
        "id": op.op_id,
        "provider": op.provider,
        "purpose": _text(op.purpose),
        "stage": _text(op.stage),
        "attempts": list(op.attempts),
        "targets": targets,
    }


def issue_object(issue: Issue, tool: ToolIdentity) -> dict[str, object]:
    """Return one issue; the command appears only when it is exactly known."""
    ref, argv = issue.ref, issue_command(issue, tool)
    return {
        "type": issue.type.value,
        "provider": issue.provider,
        "kind": _text(issue.kind),
        "id": None if ref is None else ref.native_id,
        "qualified_id": None if ref is None else qualified(ref),
        "attempt_id": issue.attempt_id,
        "operation_id": issue.operation_id,
        "stage": issue.stage,
        "remaining": issue.remaining,
        "at": issue.at,
        "label": issue.label,
        "pin_name": issue.pin_name,
        "delete_id": issue.delete_id,
        "action": issue.action,
        "command": None if argv is None else {"argv": list(argv), "shell": join(argv)},
    }


def problem_object(problem: ProviderProblem) -> dict[str, object]:
    """Return one inventory failure by its classification alone."""
    return {
        "provider": problem.provider,
        "kind": _text(problem.kind),
        "coverage": _text(problem.coverage),
        "reason": _text(problem.reason),
        "cause": _text(problem.cause),
    }


def coverage_object(item: BillingCoverage) -> dict[str, object]:
    """Return one billing scope, its retrieval state and verified coverage."""
    return {
        "provider": item.provider,
        "state": _text(item.state),
        "kind": None if item.kind is None else item.kind.value,
        "id": None if item.ref is None else qualified(item.ref),
        "eligible": item.eligible,
        "covered": window_object(item.covered),
        "cause": _text(item.cause),
    }
