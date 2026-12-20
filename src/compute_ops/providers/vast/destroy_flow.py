#!/usr/bin/env python3
# Destroy one Vast instance or volume deliberately, by its whole-number ID.
"""Convert the wire ID and the legacy absence wording; the policy lives in core."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_gone import TargetGoneError
from compute_ops.core.destroy_run import destroy
from compute_ops.core.native_ids import native_text
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.destroy_gone import absent
from compute_ops.providers.vast.destroy_send import PROVIDER, VastDeletionPort

if TYPE_CHECKING:
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.destroy_run import Plan
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.vast.vast_client import VastClient


def destroy_by_number(
    client: VastClient,
    access: StateAccess,
    request: tuple[ResourceKind, int, DestructionPreview],
    plan: Plan,
) -> None:
    """Destroy one kind and number, reporting absence in the operator's words."""
    kind, vast_id, preview = request
    target = Target(ResourceId(PROVIDER, native_text(vast_id)), kind)
    try:
        destroy(VastDeletionPort(client), access, target, preview, plan)
    except TargetGoneError as gone:
        name = access.tool.command_name
        raise absent(kind, vast_id, name, closed=gone.closed) from gone


def destroy_instance_deliberately(
    client: VastClient,
    access: StateAccess,
    instance_vast_id: int,
    preview: DestructionPreview,
    plan: Plan,
) -> None:
    """Destroy one instance; the volume it used is never touched."""
    request = (ResourceKind.INSTANCE, instance_vast_id, preview)
    destroy_by_number(client, access, request, plan)


def destroy_volume_deliberately(
    client: VastClient,
    access: StateAccess,
    volume_vast_id: int,
    preview: DestructionPreview,
    plan: Plan,
) -> None:
    """Delete one volume; a fresh rental's volume only after its instance."""
    request = (ResourceKind.VOLUME, volume_vast_id, preview)
    destroy_by_number(client, access, request, plan)
