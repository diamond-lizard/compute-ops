"""Shared fixtures for the report connection tests: real pins, no ssh started."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from retrieval_support import KEY_PATH

from compute_ops.core.reports.report_connection import connect
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.endpoint_kind import EndpointKind
from compute_ops.providers.base.provider_inventory import (
    InstanceInfo,
    InstanceState,
    SshEndpoint,
)
from compute_ops.providers.base.provider_rates import BandwidthRates

if TYPE_CHECKING:
    from retrieval_support import Pinned

    from compute_ops.core.reports.report_connection import ReportConnection
    from compute_ops.providers.base.identity import ResourceId

ENDPOINT = SshEndpoint(
    host="proxy", port=100, user="root", kind=EndpointKind.PROXY, file_transfer=True
)


def info(ref: ResourceId, endpoint: SshEndpoint | None = ENDPOINT) -> InstanceInfo:
    """Return a running observation of ``ref`` at ``endpoint``."""
    return InstanceInfo(
        ref=ref,
        label=None,
        state=InstanceState.RUNNING,
        raw_state="running",
        message=None,
        started_at=datetime(2026, 1, 1, tzinfo=UTC),
        endpoint=endpoint,
        bandwidth=BandwidthRates(),
        extras={},
    )


def connection(
    held: Pinned, endpoint: SshEndpoint | None = ENDPOINT
) -> ReportConnection | None:
    """Describe the connection of the pinned instance as a report would."""
    row = info(held.identity, endpoint)
    return connect(row, KEY_PATH, held.lookup, DEFAULT_TOOL_IDENTITY)


def unrecorded(found: ReportConnection | None) -> ReportConnection:
    """Assert the connection exists but shows no pin, options or reach command."""
    assert found is not None
    assert not found.host_key_recorded
    assert found.known_hosts is None
    assert found.options is None
    assert found.reach is None
    assert found.record_command is not None
    return found
