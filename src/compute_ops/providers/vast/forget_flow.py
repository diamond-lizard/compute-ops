#!/usr/bin/env python3
# Forget the local record of one vanished Vast resource, once shown and agreed.
"""Convert the wire ID; verifying absence and settling live in core."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.forget_run import forget
from compute_ops.core.native_ids import native_text
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.destroy_send import PROVIDER, VastDeletionPort

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.vast.vast_client import VastClient


def forget_record(
    client: VastClient,
    access: StateAccess,
    kind: ResourceKind,
    vast_id: int,
    confirmation: Confirmation,
) -> list[str]:
    """Discard the local record of one kind and number, and return what went."""
    target = Target(ResourceId(PROVIDER, native_text(vast_id)), kind)
    return forget(VastDeletionPort(client), access, target, confirmation)
