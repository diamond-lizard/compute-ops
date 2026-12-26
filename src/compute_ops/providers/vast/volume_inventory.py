#!/usr/bin/env python3
# Read live volume inventory without guessing size, attachments or absence.
"""An observed volume ID is evidence, not proof of settled name-based recovery."""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.providers.base.provider_observation import (
    ExactMatch,
    Inconclusive,
    observe_label,
)
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError
from compute_ops.providers.vast.volume_rows import read_volume_rows

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.vast_client import VastClient


def list_volume_info(client: VastClient) -> list[VolumeInfo]:
    """Return an unfiltered volume observation; refuse partial or duplicate IDs."""
    return [volume for volume, _ in read_volume_rows(client)]


def get_volume_info(client: VastClient, ref: ResourceId) -> LookupResult[VolumeInfo]:
    """Return an observed exact ID without inferring absence from missing rows."""
    if ref.provider != "vast" or native_number(ref.native_id) <= 0:
        message = "expected a positive Vast volume reference"
        raise ValueError(message)
    try:
        volumes = list_volume_info(client)
    except MalformedResponseError:
        return Inconclusive.INCOMPLETE_INVENTORY
    except VastApiError:
        return Inconclusive.FAILED_READ
    for volume in volumes:
        if volume.ref == ref:
            return ExactMatch(volume)
    return Inconclusive.INCOMPLETE_INVENTORY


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
