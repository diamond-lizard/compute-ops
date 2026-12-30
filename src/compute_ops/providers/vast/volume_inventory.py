#!/usr/bin/env python3
# Read live volume inventory without guessing size, attachments or absence.
"""An observed volume ID is evidence, not proof of settled name-based recovery."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.providers.base.provider_observation import (
    ExactMatch,
    Inconclusive,
    observe_label,
)
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError
from compute_ops.providers.vast.volume_attachments import (
    attached_instances,
    instance_listing,
)
from compute_ops.providers.vast.volume_rows import read_volume_rows

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record
    from compute_ops.providers.vast.volume_rows import VolumeRow


def _with_users(row: VolumeRow, listing: list[Record] | None) -> VolumeInfo:
    number = native_number(row.info.ref.native_id)
    users = attached_instances(number, row.instances, listing)
    return replace(row.info, attached_instances=users)


def _row(client: VastClient, ref: ResourceId) -> LookupResult[VolumeRow]:
    if ref.provider != "vast" or native_number(ref.native_id) <= 0:
        message = "expected a positive Vast volume reference"
        raise ValueError(message)
    try:
        rows = read_volume_rows(client)
    except MalformedResponseError:
        return Inconclusive.INCOMPLETE_INVENTORY
    except VastApiError:
        return Inconclusive.FAILED_READ
    for row in rows:
        if row.info.ref == ref:
            return ExactMatch(row)
    return Inconclusive.INCOMPLETE_INVENTORY


def list_volume_info(client: VastClient) -> list[VolumeInfo]:
    """Return an unfiltered volume observation; refuse partial or duplicate IDs."""
    return [row.info for row in read_volume_rows(client)]


def list_attached_volume_info(client: VastClient) -> list[VolumeInfo]:
    """Return every volume with its users, reading instances only if one exists."""
    rows = read_volume_rows(client)
    if not rows:
        return []
    listing = instance_listing(client)
    return [_with_users(row, listing) for row in rows]


def get_volume_info(client: VastClient, ref: ResourceId) -> LookupResult[VolumeInfo]:
    """Return an observed exact ID without inferring absence from missing rows."""
    found = _row(client, ref)
    return ExactMatch(found.value.info) if isinstance(found, ExactMatch) else found


def get_attached_volume_info(
    client: VastClient, ref: ResourceId
) -> LookupResult[VolumeInfo]:
    """Return the exact volume with what both listings say about its users."""
    found = _row(client, ref)
    if not isinstance(found, ExactMatch):
        return found
    return ExactMatch(_with_users(found.value, instance_listing(client)))


def find_volume_info(client: VastClient, label: str) -> LookupResult[VolumeInfo]:
    """Name uniqueness and negative lookup are not verified for Vast volumes."""
    try:
        volumes = list_volume_info(client)
    except MalformedResponseError:
        return Inconclusive.INCOMPLETE_INVENTORY
    except VastApiError:
        return Inconclusive.FAILED_READ
    visible = observe_label(
        volumes, label, lambda v: v.label, complete=True, unlabelled_id=None
    )
    if isinstance(visible, Inconclusive):
        return visible
    return Inconclusive.INCOMPLETE_INVENTORY
