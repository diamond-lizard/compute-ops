#!/usr/bin/env python3
# Prove from a complete provider listing that one kind of resource is not there.
"""An unreachable account is a question, never an answer."""

from typing import TYPE_CHECKING

from compute_ops.core.forgetting import StillOnAccountError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.vast_instance_listing import list_instances
from compute_ops.providers.vast.vast_volumes import list_volumes

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient


def require_absent(client: VastClient, kind: ResourceKind, vast_id: int) -> None:
    """Refuse while the account still lists this kind under this identifier.

    Only the named kind is listed and compared, so a different kind that
    happens to share the number can neither block nor be hidden by this.
    """
    if kind is ResourceKind.INSTANCE:
        listed = list_instances(client)
    else:
        listed = list_volumes(client)
    if any(record.get("id") == vast_id for record in listed):
        raise StillOnAccountError(kind.value, vast_id)
