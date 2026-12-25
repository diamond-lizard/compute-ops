#!/usr/bin/env python3
# Project one Vast instance observation without inventing an SSH address.
"""Decode what the provider reports for the exact instance identity."""

import re
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from compute_ops.providers.base.endpoint_kind import EndpointKind
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import InstanceInfo, SshEndpoint
from compute_ops.providers.base.provider_rates import BandwidthRates, RateAvailability
from compute_ops.providers.base.ssh_target import DEFAULT_USER
from compute_ops.providers.vast.instance_extras import instance_extras
from compute_ops.providers.vast.instance_start import started_at
from compute_ops.providers.vast.observed_state import observed_state
from compute_ops.providers.vast.provider_endpoint import reported_endpoint
from compute_ops.providers.vast.quote_prices import published_rate
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_payloads import whole_number_under

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record

DESCRIPTION = "decode a Vast instance observation"
_SSH_USER = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*")


def _text(record: Record, field: str) -> str | None:
    value = record.get(field)
    return value if isinstance(value, str) else None


def _endpoint(record: Record, identifier: int) -> SshEndpoint | None:
    user = record.get("ssh_user")
    if user is None:
        user = DEFAULT_USER
    elif not isinstance(user, str) or not _SSH_USER.fullmatch(user):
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
    """Verify identity and map the state.

    No SSH host or port is invented; an omitted or null user is the default one.
    """
    identifier = whole_number_under(record, "id", DESCRIPTION)
    if identifier <= 0 or (expected is not None and identifier != expected):
        raise MalformedResponseError(DESCRIPTION, "instance identity does not match")
    state, raw_state = observed_state(record)
    hourly = published_rate(record, "dph_total", "hour")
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
        compute_rate=hourly or RateAvailability.UNKNOWN,
    )
