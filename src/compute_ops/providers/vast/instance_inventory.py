#!/usr/bin/env python3
# Expose Vast instance inventory with typed, exact lookup outcomes.
"""Never turn a failed or contradictory read into a negative observation."""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.vast.instance_observation import instance_info
from compute_ops.providers.vast.vast_errors import MalformedResponseError, VastApiError
from compute_ops.providers.vast.vast_instances import get_instance
from compute_ops.providers.vast.verified_inventory import (
    complete_instance_records,
    observe_instance_label,
)

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import InstanceInfo
    from compute_ops.providers.base.provider_observation import LookupResult
    from compute_ops.providers.vast.vast_client import VastClient


def list_instance_info(client: VastClient) -> list[InstanceInfo]:
    """Return the complete unfiltered inventory, or fail before publishing rows."""
    return [instance_info(row) for row in complete_instance_records(client)]


def get_instance_info(
    client: VastClient, ref: ResourceId
) -> LookupResult[InstanceInfo]:
    """Check the qualified target before reading and verify the returned ID."""
    if ref.provider != "vast":
        message = "expected a Vast instance reference"
        raise ValueError(message)
    identifier = native_number(ref.native_id)
    if identifier <= 0:
        message = "expected a positive Vast instance identifier"
        raise ValueError(message)
    try:
        row = get_instance(client, identifier)
        if row is None:
            return CompleteNegative()
        return ExactMatch(instance_info(row, expected=identifier))
    except MalformedResponseError:
        return Inconclusive.INCOMPLETE_INVENTORY
    except VastApiError:
        return Inconclusive.FAILED_READ


def find_instance_info(client: VastClient, label: str) -> LookupResult[InstanceInfo]:
    """Report typed evidence only when the exact label match could be decoded."""
    observation = observe_instance_label(client, label)
    if not isinstance(observation, ExactMatch):
        return observation
    try:
        return ExactMatch(instance_info(observation.value))
    except MalformedResponseError:
        return Inconclusive.INCOMPLETE_INVENTORY
