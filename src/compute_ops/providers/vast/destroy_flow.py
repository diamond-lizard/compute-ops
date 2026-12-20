#!/usr/bin/env python3
# Destroy one instance or volume deliberately, once it has been shown and agreed.
"""Confirm outside the writer, then charge, send and settle under one writer."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_binding import require_bound, require_read
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.destruction import require_agreement
from compute_ops.core.native_ids import native_text
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.destroy_gone import absent, is_gone
from compute_ops.providers.vast.destroy_send import Subject, observed
from compute_ops.providers.vast.destroy_spend import spend
from compute_ops.providers.vast.destroy_tries import Tries

from .destroy_recovery import require_interactive_answer, start

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.state.deletion_types import DeleteBudget
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class Plan:
    """How this destruction is agreed to, budgeted and paced."""

    confirmation: Confirmation
    budget: DeleteBudget
    sleep: Callable[[float], None]


def destroy(
    client: VastClient,
    access: StateAccess,
    request: tuple[ResourceKind, int, DestructionPreview],
    plan: Plan,
) -> None:
    """Destroy one target, disposing of its pin file first and again after.

    Nothing is sent unless confirmed, verified and still listed, and the answer
    must still stand for the installation and recorded facts the preview was
    read from. Under a pending recovery it must be interactive and match the
    preview's own reading. A target the account no longer lists, whose pending
    deletion the preview offered to close, has that deletion closed without
    any send, and is then reported gone.
    """
    kind, vast_id, preview = request
    require_read(preview)
    require_agreement(preview, plan.confirmation)
    proof = require_proof(access.verify())
    identity = ResourceId(proof.provider, native_text(vast_id))
    subject = Subject(identity, kind, vast_id)
    require_interactive_answer(access.root, subject, plan.confirmation)
    with writer(access.root) as owner:
        require_bound(access.root, proof, (kind, vast_id), preview)
        dispose_pin(owner, proof, identity, kind, access.clock())
        check = observed(client, subject)
        gone = is_gone((kind, vast_id), preview, check, access.tool.command_name)
        tries = Tries(client, access, owner, proof, subject, plan.budget, plan.sleep)
        intent, check = start(tries, check, preview.recovery, plan.confirmation)
        try:
            spend(tries, intent, check)
        finally:
            tries.release(intent.op_id)
        dispose_pin(owner, proof, identity, kind, access.clock())
        if gone:
            raise absent(kind, vast_id, access.tool.command_name, closed=True)


def destroy_instance_deliberately(
    client: VastClient,
    access: StateAccess,
    instance_vast_id: int,
    preview: DestructionPreview,
    plan: Plan,
) -> None:
    """Destroy one instance; the volume it used is never touched."""
    destroy(client, access, (ResourceKind.INSTANCE, instance_vast_id, preview), plan)


def destroy_volume_deliberately(
    client: VastClient,
    access: StateAccess,
    volume_vast_id: int,
    preview: DestructionPreview,
    plan: Plan,
) -> None:
    """Delete one volume; a fresh rental's volume only after its instance."""
    request = (ResourceKind.VOLUME, volume_vast_id, preview)
    destroy(client, access, request, plan)
