#!/usr/bin/env python3
# Project one Vast instance observation without supplying invented SSH facts.
"""Decode only evidence reported for the exact instance identity."""

import re
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from compute_ops.providers.base.endpoint_kind import EndpointKind
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import (
    InstanceInfo,
    InstanceState,
    SshEndpoint,
)
from compute_ops.providers.base.provider_rates import BandwidthRates, RateAvailability
from compute_ops.providers.vast.instance_extras import instance_extras
from compute_ops.providers.vast.instance_start import started_at
from compute_ops.providers.vast.provider_endpoint import reported_endpoint
from compute_ops.providers.vast.quote_prices import published_rate
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_payloads import text_under, whole_number_under

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record

DESCRIPTION = "decode a Vast instance observation"
_SSH_USER = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*")
_STATES = {
    "creating": InstanceState.PROVISIONING,
    "starting": InstanceState.STARTING,
    "loading": InstanceState.STARTING,
    "running": InstanceState.RUNNING,
    "stopped": InstanceState.STOPPED,
    "exited": InstanceState.STOPPED,
    "error": InstanceState.FAILED,
    "failed": InstanceState.FAILED,
}


def _text(record: Record, field: str) -> str | None:
    value = record.get(field)
    return value if isinstance(value, str) else None


def _endpoint(record: Record, identifier: int) -> SshEndpoint | None:
    user = _text(record, "ssh_user")
    if user is None or not _SSH_USER.fullmatch(user):
        return None
    reported = reported_endpoint(record, identifier)
    if reported is None:
        return None
    host, port = reported
    return SshEndpoint(
        host=host, port=port, user=user, kind=EndpointKind.PROXY, file_transfer=True
    )


def _started(record: Record) -> datetime | None:
    stamp = started_at(record)
    if stamp is None:
        return None
    try:
        return datetime.fromtimestamp(stamp, UTC)
    except OverflowError, OSError, ValueError:
        return None


def instance_info(record: Record, *, expected: int | None = None) -> InstanceInfo:
    """Verify identity and map known states; absent SSH fields remain absent."""
    identifier = whole_number_under(record, "id", DESCRIPTION)
    if identifier <= 0 or (expected is not None and identifier != expected):
        raise MalformedResponseError(DESCRIPTION, "instance identity does not match")
    raw_state = text_under(record, "actual_status", DESCRIPTION)
    state = _STATES.get(raw_state)
    if state is None:
        raise MalformedResponseError(DESCRIPTION, "unrecognised instance state")
    inbound = published_rate(record, "inet_down_cost", "GB")
    outbound = published_rate(record, "inet_up_cost", "GB")
    return InstanceInfo(
        ref=ResourceId("vast", str(identifier)),
        label=_text(record, "label"),
        state=state,
        raw_state=raw_state,
        message=_text(record, "status_msg"),
        started_at=_started(record),
        endpoint=_endpoint(record, identifier),
        bandwidth=BandwidthRates(
            inbound=inbound or RateAvailability.UNKNOWN,
            outbound=outbound or RateAvailability.UNKNOWN,
        ),
        extras=instance_extras(record),
    )
