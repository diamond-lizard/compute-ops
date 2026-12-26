#!/usr/bin/env python3
# Imported by the markdown report: say whose API key may not show every instance.
"""The warning stands once per provider, so an empty report is not read as all."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_text import line_safe
from compute_ops.providers.base.verified_account import UNSEEN_INSTANCES_WARNING

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import Report


def key_section(report: Report) -> str:
    """Name each provider whose key was not shown to see every instance."""
    lines = [
        f"- {line_safe(name)}: {UNSEEN_INSTANCES_WARNING}" for name in report.unsighted
    ]
    return "## API key\n\n" + "\n".join(lines) if lines else ""
