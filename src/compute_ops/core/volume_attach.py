#!/usr/bin/env python3
# Build the volume an instance comes up with from the durable attachment link.
"""Never allocates, substitutes or guesses: no confirmed link means no attachment."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_shape import VolumeAttachment
from compute_ops.core.native_ids import native_number

if TYPE_CHECKING:
    from compute_ops.core.state.rental import Rental
    from compute_ops.providers.base.identity import ResourceId


def attachment_for(
    policy: Rental, attached: ResourceId | None
) -> VolumeAttachment | None:
    """Return the volume the dispatch durably links, mounted where agreed.

    Called only with what the rental's own dispatch recorded, so the outbound
    shape cannot name a volume the state never authorised for this operation.
    """
    mount = policy.attachment
    if attached is None or mount is None:
        return None
    return VolumeAttachment(mount.path, native_number(attached.native_id))
