#!/usr/bin/env python3
# Assemble reports and render them with a fixed clock for render tests.
"""Sections default to empty; a test names only what it exercises."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from common_render_facts import NOW

from compute_ops.core.reports.report_output import (
    RenderedReport,
    RenderOptions,
    ReportMode,
    render_report,
)
from compute_ops.core.reports.report_types import Report

if TYPE_CHECKING:
    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.reports.report_billing_types import BillingCoverage
    from compute_ops.core.reports.report_operation_types import OperationRow
    from compute_ops.core.reports.report_types import (
        ForeignRows,
        ProviderProblem,
        ReportRow,
    )


@dataclass(frozen=True, slots=True)
class Parts:
    """The report sections a test fills in; the rest stay empty."""

    resources: tuple[ReportRow, ...] = ()
    other: tuple[ForeignRows, ...] = ()
    operations: tuple[OperationRow, ...] = ()
    issues: tuple[Issue, ...] = ()
    errors: tuple[ProviderProblem, ...] = ()
    billing: tuple[BillingCoverage, ...] = ()
    unsighted: tuple[str, ...] = ()


def report(parts: Parts | None = None) -> Report:
    """Assemble a report from the sections a test supplied."""
    parts = parts or Parts()
    return Report(
        root=Path("/state"),
        resources=parts.resources,
        other_resources=parts.other,
        operations=parts.operations,
        issues=parts.issues,
        provider_errors=parts.errors,
        billing_coverage=parts.billing,
        unsighted=parts.unsighted,
    )


def render(
    found: Report, mode: ReportMode = ReportMode.STATUS, *, as_json: bool = True
) -> RenderedReport:
    """Render with a fixed clock and no warning sink."""
    options = RenderOptions(mode=mode, as_json=as_json, now=NOW)
    return render_report(found, options)


def decoded(found: Report) -> dict[str, Any]:
    """Render as JSON and decode the whole of stdout."""
    return json.loads(render(found).text)  # type: ignore[no-any-return]
