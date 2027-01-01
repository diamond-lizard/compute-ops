#!/usr/bin/env python3
# Imported by the deletion port: look for one instance by ID or label in a listing.
"""One complete traversal; a failed or malformed one shows nothing either way."""

from typing import TYPE_CHECKING

from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.vast.instance_inventory import list_instance_info
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.vast.vast_client import VastClient


def survey_instance(
    client: VastClient, instance: ResourceId | None, label: str
) -> Presence:
    """Say LIVE if the ID or the exact label is listed, ABSENT if neither is."""
    try:
        rows = list_instance_info(client)
    except VastApiError:
        return Presence.UNKNOWN
    listed = any(row.ref == instance or row.label == label for row in rows)
    return Presence.LIVE if listed else Presence.ABSENT


def listed_label(client: VastClient, instance: ResourceId) -> str | None:
    """Return the label listed for the ID; None if none can be read for it."""
    try:
        rows = list_instance_info(client)
    except VastApiError:
        return None
    return next((row.label for row in rows if row.ref == instance), None)
