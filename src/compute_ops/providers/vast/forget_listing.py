#!/usr/bin/env python3
# Imported by compute_ops.api_forget: the Vast port both ways of forgetting use.
"""One complete listing names which IDs and labels the account shows."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.providers.vast.destroy_send import VastDeletionPort
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.verified_inventory import complete_instance_records

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient


def listed_among(
    client: VastClient, ids: frozenset[str], labels: frozenset[str]
) -> frozenset[str] | None:
    """Name which of these IDs and exact labels are listed, or None if unsure."""
    try:
        rows = complete_instance_records(client)
    except VastApiError:
        return None
    by_id = {f"vast:{row['id']}" for row in rows if str(row["id"]) in ids}
    # A label which is not text is no label, as everywhere else in a listing.
    texts = (row.get("label") for row in rows)
    by_label = {f"label {x}" for x in texts if isinstance(x, str) and x in labels}
    return frozenset(by_id | by_label)


@dataclass(frozen=True, slots=True)
class VastForgetPort(VastDeletionPort):
    """The deletion port, which can also look for several IDs and labels."""

    def listed(
        self, ids: frozenset[str], labels: frozenset[str]
    ) -> frozenset[str] | None:
        """Name which of these IDs and labels one complete listing shows."""
        return listed_among(self.client, ids, labels)
