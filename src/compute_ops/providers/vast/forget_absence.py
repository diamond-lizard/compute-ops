#!/usr/bin/env python3
# Read from a complete provider listing whether one instance is on the account.
"""An unreadable or inconsistent listing is a question, never an answer."""

from typing import TYPE_CHECKING

from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.verified_inventory import complete_instance_records

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def not_shown(client: VastClient, vast_id: int) -> str:
    """Give up on a missed startup read only if a complete listing omits it too."""
    if instance_inventory(client, vast_id) is Presence.ABSENT:
        raise InstanceAbsentError(vast_id)
    return "the provider did not show it"


def listed_record(client: VastClient, vast_id: int) -> Record | None:
    """Return the instance's row, or None only where a complete listing omits it.

    A listing that cannot be read raises the failure it met.
    """
    records = complete_instance_records(client)
    return next((row for row in records if row.get("id") == vast_id), None)


def instance_inventory(client: VastClient, vast_id: int) -> Presence:
    """Return LIVE, ABSENT or UNKNOWN from every page of the instance listing.

    ABSENT only follows a traversal that passed every consistency check: a
    failed read, a missing count or cursor, or any malformed row is UNKNOWN.
    """
    try:
        records = complete_instance_records(client)
    except VastApiError:
        return Presence.UNKNOWN
    listed = any(record.get("id") == vast_id for record in records)
    return Presence.LIVE if listed else Presence.ABSENT
