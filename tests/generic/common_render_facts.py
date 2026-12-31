#!/usr/bin/env python3
# Fix the clock, label, accepted terms and endpoints that render tests share.
"""Plain constants and builders; nothing here reads state or a provider."""

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from compute_ops.core.reports.report_connection import ReportConnection
from compute_ops.core.state.terms import (
    Applicability,
    Bandwidth,
    InstanceTerms,
    Quote,
    VolumeTerms,
)
from compute_ops.providers.base.endpoint_kind import EndpointKind

NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)
LABEL = "compute_ops_" + "ab" * 16
NONE = Bandwidth(Applicability.NOT_APPLICABLE)


def instance_quote(rate: str = "0.5") -> Quote:
    """Build accepted instance terms at the given hourly rate."""
    return Quote("offer", "USD", InstanceTerms(10, Decimal(rate), NONE, NONE))


def volume_quote() -> Quote:
    """Build accepted volume terms at a fixed monthly rate per gigabyte."""
    return Quote("cap", "USD", VolumeTerms(10, Decimal("0.2"), Decimal("0.001"), 20))


def link(*, pinned: bool = True) -> ReportConnection:
    """Build a proxy endpoint, pinned or awaiting a recorded host key."""
    return ReportConnection(
        destination="root@h.example",
        options=("-p", "22") if pinned else None,
        host="h.example",
        port=22,
        user="root",
        identity_file=Path("/keys/id"),
        known_hosts=Path("/pins/kh") if pinned else None,
        host_key_recorded=pinned,
        kind=EndpointKind.PROXY,
        file_transfer=True,
        reach="ssh -p 22 root@h.example" if pinned else None,
        record_command=None if pinned else "compute-ops record-host-key vast:1",
    )
