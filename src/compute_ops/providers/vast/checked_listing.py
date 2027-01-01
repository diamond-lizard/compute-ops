#!/usr/bin/env python3
# Read what the provider lists for one instance, through the proven client.
"""Fetch the endpoint, and the label beside it, from one exact fresh record."""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.provider_endpoint import reported_endpoint
from compute_ops.providers.vast.vast_instances import get_instance

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


def fresh_listing(
    client: VastClient, instance: ResourceId, proof: VerifiedAccount
) -> tuple[tuple[str, int], str | None]:
    """Return the endpoint and label the provider reports for the instance now.

    The label is None where the record names none. The endpoint is refused as by
    ``fresh_target``, except that the login user is not judged, because nothing
    logs in here. The record is judged by ``reported_endpoint``, and no private
    key is involved.
    """
    if instance.provider != proof.provider:
        message = "The instance belongs to another provider than the account"
        raise UnverifiedPinError(message)
    vast_id = native_number(instance.native_id)
    record = get_instance(client, vast_id)
    if record is None:
        raise InstanceAbsentError(vast_id)
    endpoint = reported_endpoint(record, vast_id)
    if endpoint is None:
        message = "The provider record is not an exact one for this instance"
        raise UnverifiedPinError(message)
    label = record.get("label")
    return endpoint, label if isinstance(label, str) and label else None


def fresh_endpoint(
    client: VastClient, instance: ResourceId, proof: VerifiedAccount
) -> tuple[str, int]:
    """Return only the host and port of ``fresh_listing``."""
    return fresh_listing(client, instance, proof)[0]
