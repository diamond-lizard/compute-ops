#!/usr/bin/env python3
# Derive who uses a Vast volume from both listings; unreadable is never empty.
"""The volume row names instances, and instance rows name volumes.

An empty answer needs a readable empty list on the volume and a complete
instance listing in which every row plainly names other volumes or none.
"""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_text
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.verified_inventory import complete_instance_records
from compute_ops.providers.vast.volume_mentions import (
    entry_instances,
    mentions_volume,
    plain_volume_info,
    whole_id,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def instance_listing(client: VastClient) -> list[Record] | None:
    """Return the complete instance listing, or None when it cannot be had."""
    try:
        return complete_instance_records(client)
    except VastApiError:
        return None


def new_volume_provable(client: VastClient) -> bool:
    """Say whether the instance listing could show a volume yet to be made free.

    It must be complete, and every instance must plainly name its volumes or none.
    """
    listing = instance_listing(client)
    return listing is not None and all(map(plain_volume_info, listing))


def attached_instances(
    volume: int, entries: object, listing: Sequence[Record] | None
) -> tuple[ResourceId, ...] | None:
    """Return the known users, an empty tuple only if proven, else None.

    ``listing`` holds complete instance rows, whose IDs are already validated.
    """
    said = {
        number: mentions_volume(row, volume)
        for row in listing or ()
        if (number := whole_id(row.get("id"))) is not None
    }
    silent = listing is not None and all(one is False for one in said.values())
    found = {number for number, one in said.items() if one}
    found |= entry_instances(entries, set(said))
    if found:
        return tuple(ResourceId("vast", native_text(one)) for one in sorted(found))
    return () if silent and entries == [] else None
