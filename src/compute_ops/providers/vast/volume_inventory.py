#!/usr/bin/env python3
# Read live volume inventory without guessing size, attachments or absence.
"""An observed volume ID is evidence, not proof of settled name-based recovery."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import VolumeInfo
from compute_ops.providers.base.provider_observation import (
    ExactMatch,
    Inconclusive,
    observe_label,
)
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError
from compute_ops.providers.vast.vast_payloads import records_under, whole_number_under
from compute_ops.providers.vast.vast_volumes import VOLUMES_PATH
from compute_ops.providers.vast.volume_names import NAME_FIELDS

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record

DESCRIPTION = "read Vast volume observations"


def _volume_info(record: Record) -> VolumeInfo:
    identifier = whole_number_under(record, "id", DESCRIPTION)
    if identifier <= 0:
        raise MalformedResponseError(DESCRIPTION, "invalid volume identifier")
    names = {
        name
        for field in NAME_FIELDS
        if isinstance(name := record.get(field), str) and name
    }
    state = record.get("status")
    machine = record.get("machine_id")
    valid_machine = (
        isinstance(machine, int) and not isinstance(machine, bool) and machine > 0
    )
    return VolumeInfo(
        ref=ResourceId("vast", str(identifier)),
        label=names.pop() if len(names) == 1 else None,
        state=state if isinstance(state, str) else None,
        size_gb=None,
        attached_instances=None,
        extras={"vast": {"machine_id": machine if valid_machine else None}},
    )


def list_volume_info(client: VastClient) -> list[VolumeInfo]:
    """Return an unfiltered volume observation; refuse partial or duplicate IDs."""
    payload = client.perform(ApiCall(CallKind.READ, "GET", VOLUMES_PATH, DESCRIPTION))
    if isinstance(payload, Mapping) and payload.get("next_token") is not None:
        raise MalformedResponseError(DESCRIPTION, "unexpected volume cursor")
    volumes = [
        _volume_info(row) for row in records_under(payload, "volumes", DESCRIPTION)
    ]
    if len({volume.ref for volume in volumes}) != len(volumes):
        raise MalformedResponseError(DESCRIPTION, "duplicate volume identifier")
    return volumes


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
