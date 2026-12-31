#!/usr/bin/env python3
# Imported by the deletion port: what one read says of an instance or a volume.
"""A failed or unreadable read is unknown, never absent."""

from typing import TYPE_CHECKING

from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
)
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_instances import get_instance
from compute_ops.providers.vast.volume_inventory import get_volume_info

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Target
    from compute_ops.providers.vast.vast_client import VastClient


def instance_presence(client: VastClient, number: int) -> Presence:
    """Read one instance; only a record carrying exactly this ID is live."""
    try:
        record = get_instance(client, number)
    except MalformedResponseError:
        return Presence.UNKNOWN
    if record is None:
        return Presence.ABSENT
    seen = record.get("id")
    exact = isinstance(seen, int) and not isinstance(seen, bool) and seen == number
    return Presence.LIVE if exact else Presence.UNKNOWN


def volume_presence(client: VastClient, target: Target) -> Presence:
    """Read the volume listing; only one read whole can show a volume absent."""
    found = get_volume_info(client, target.identity)
    if isinstance(found, ExactMatch):
        return Presence.LIVE
    absent = isinstance(found, CompleteNegative)
    return Presence.ABSENT if absent else Presence.UNKNOWN
