#!/usr/bin/env python3
# Import compute_ops.reports for setup checks, searches and the account report.
"""Supported read-only operations, with the types they take and return.

None of these records anything or changes anything at the provider. Consume a
report through ``render_report``: the attributes of ``RecoveryReport`` may
change in any 0.x release.
"""

from compute_ops.api_reports import (
    build_report,
    search_capacity,
    search_instances,
    search_with_volume,
)
from compute_ops.core.check_results import CheckResult, CheckStatus
from compute_ops.core.reports.report_billing_types import ChargeRequest
from compute_ops.core.reports.report_links import ConnectionSetup
from compute_ops.core.reports.report_output import (
    RenderedReport,
    RenderOptions,
    ReportMode,
    render_report,
)
from compute_ops.core.reports.report_recovery_types import RecoveryReport
from compute_ops.core.search import InstanceQuery
from compute_ops.providers.base.provider_filters import Requirement
from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote
from compute_ops.providers.vast.setup_check import run_checks as check_setup

__all__ = [
    "ChargeRequest",
    "CheckResult",
    "CheckStatus",
    "ConnectionSetup",
    "InstanceQuery",
    "Quote",
    "RecoveryReport",
    "RenderOptions",
    "RenderedReport",
    "ReportMode",
    "Requirement",
    "VolumeQuote",
    "build_report",
    "check_setup",
    "render_report",
    "search_capacity",
    "search_instances",
    "search_with_volume",
]
