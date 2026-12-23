#!/usr/bin/env python3
# Render a report as text with its exit code, warning through an injected sink.
"""Pure rendering: stdout text and exit code are returned; diagnostics go elsewhere."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_json import render_json
from compute_ops.core.reports.report_markdown import render_markdown
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY, ToolIdentity

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from compute_ops.core.reports.report_types import Report


class ReportMode(StrEnum):
    """Which report is rendered; both share one structure and differ in exit."""

    STATUS = "status"
    RECONCILE = "reconcile"


@dataclass(frozen=True, slots=True, kw_only=True)
class RenderOptions:
    """Caller-chosen presentation: clock, tool and warning sink."""

    mode: ReportMode
    as_json: bool
    now: datetime
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY
    diagnostics: Callable[[str], None] | None = None


@dataclass(frozen=True, slots=True)
class RenderedReport:
    """What to print on stdout and the process exit status."""

    text: str
    exit_code: int


def _warning(count: int, root: str) -> str:
    return (
        f"warning: {count} live resource(s) carrying this tool's label have no "
        f"local record in state directory {line_safe(root)}"
    )


def warn_unrecorded(report: Report, sink: Callable[[str], None]) -> None:
    """Tell ``sink`` once when tool-labelled live resources lack a local record."""
    unrecorded = sum(1 for row in report.resources if row.owned and not row.recorded)
    if unrecorded:
        sink(_warning(unrecorded, str(report.root)))


def render_report(report: Report, options: RenderOptions) -> RenderedReport:
    """Render the report; warn once, off-output, about unrecorded live resources."""
    if options.diagnostics is not None:
        warn_unrecorded(report, options.diagnostics)
    mode = options.mode
    window = report.charge_window
    clock = options.now if window is None else window.end
    if options.as_json:
        text = render_json(report, clock, options.tool)
    else:
        title = f"{mode.value.title()} report"
        text = render_markdown(report, title, clock, options.tool)
    exit_code = (
        report.status_exit if mode is ReportMode.STATUS else report.reconcile_exit
    )
    return RenderedReport(text, exit_code)
