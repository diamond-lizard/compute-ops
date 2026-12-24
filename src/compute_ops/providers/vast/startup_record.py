#!/usr/bin/env python3
# Imported by the startup reads: one instance record, or None while not visible.
"""Only a record of exactly this instance, for the proven account, is returned."""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.vast.checked_target import exact_record
from compute_ops.providers.vast.forget_absence import instance_inventory
from compute_ops.providers.vast.instance_states import InstanceAbsentError

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def startup_record(
    client: VastClient, instance: ResourceId, proof: VerifiedAccount, *, sighted: bool
) -> Record | None:
    """Return the instance's record, or None while it is merely not visible.

    An instance already ``sighted`` is gone only if a complete listing omits it
    too, and then ``InstanceAbsentError`` is raised. One never seen is not
    visible yet, whatever the reads say.
    """
    try:
        return exact_record(client, instance, proof)
    except InstanceAbsentError:
        number = native_number(instance.native_id)
        if sighted and instance_inventory(client, number) is Presence.ABSENT:
            raise
        return None
