#!/usr/bin/env python3
# Imported through compute_ops.lifecycle: destroy one exact qualified target.
"""Read the preview here, then hand it to the guarded destruction unchanged."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_gone import TargetGoneError
from compute_ops.core.destroy_run import Plan
from compute_ops.core.destroy_run import destroy as destroy_previewed
from compute_ops.core.native_ids import native_number
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.destroy_send import PROVIDER, VastDeletionPort
from compute_ops.providers.vast.instance_preview import instance_preview_for
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.volume_preview import volume_preview_for

if TYPE_CHECKING:
    from compute_ops.api_types import VastSession
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.deletion_port import Target
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.state.deletion_types import DeleteBudget
    from compute_ops.core.state_access import StateAccess

type RunningWork = Callable[[ResourceId], tuple[str, ...]]
"""Name the work on one live instance that destroying it would interrupt."""

type NewBudget = Callable[[], DeleteBudget]
"""Supply the budget for a deletion that is not already pending."""


@dataclass(frozen=True, slots=True)
class DestroyPolicy:
    """Delete tries, how to wait, and what running work to warn about.

    A callable ``budget`` is asked only when the preview offers a new deletion.
    """

    budget: DeleteBudget | NewBudget
    running_work: RunningWork | None = None
    sleep: Callable[[float], None] = time.sleep


def _preview(
    session: VastSession,
    access: StateAccess,
    target: Target,
    report: RunningWork | None,
) -> DestructionPreview:
    """Read what destroying the target means from state and the provider."""
    if target.identity.provider != PROVIDER:
        message = f"{target.qualified} is not on this session's provider"
        raise StateError(message)
    number = native_number(target.identity.native_id)
    if target.kind is ResourceKind.VOLUME:
        return volume_preview_for(session.client, access, number)
    work = None if report is None else lambda _: report(target.identity)
    now = access.clock() / 1_000_000
    try:
        return instance_preview_for(
            session.client, access, number, now, running_work=work
        )
    except InstanceAbsentError as absent:
        raise TargetGoneError.unlisted(target, absent) from None


def _new_budget(
    policy: DestroyPolicy, preview: DestructionPreview
) -> DeleteBudget | None:
    """Return the budget for a new deletion, or None where none can begin."""
    if preview.acknowledged or (preview.read and preview.read.pending_deletion):
        return None
    return policy.budget() if callable(policy.budget) else policy.budget


def destroy(
    session: VastSession,
    target: Target,
    confirmation: Confirmation,
    policy: DestroyPolicy,
) -> bool:
    """Destroy exactly this instance or volume, irreversibly, once agreed.

    Running work informs the answer and never overrides it. Advance consent is
    refused while a recovery is pending. An unlisted target raises
    ``TargetGoneError``; an instance never shown is sent to and raises
    ``UnseenPendingError`` while it stays pending; an unconfirmed acknowledged
    delete raises ``AcknowledgedError``; a damaged record, ``DamagedRecordError``.
    Return True, having sent nothing, where an acknowledged instance is gone.
    """
    access = session.state
    preview = _preview(session, access, target, policy.running_work)
    plan = Plan(confirmation, _new_budget(policy, preview), policy.sleep)
    port = VastDeletionPort(session.client)
    return destroy_previewed(port, access, target, preview, plan)
