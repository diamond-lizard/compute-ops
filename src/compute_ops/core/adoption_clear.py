#!/usr/bin/env python3
# Imported by adoption writes: end what was recorded before, ahead of a new record.
"""The instance's gone record goes first, so the new record trusts no old key."""

from typing import TYPE_CHECKING

from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.adoption_past import end_cleanups
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.recovery_progress import Action, Resolution
from compute_ops.core.state.removal import remove_record
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from compute_ops.core.adoption_state import Local
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.resources import Target


def audit(target: Target, at: int) -> Resolution:
    """Name the adoption for the recovery trail."""
    return Resolution(
        action=Action.ADOPT,
        kind=target.kind,
        native_id=target.identity.native_id,
        at=at,
    )


def affected(target: Target, local: Local) -> tuple[ResourceId, ...]:
    """Name the instance and those whose gone record gives way to it."""
    provider = target.identity.provider
    others = (ResourceId(provider, n) for n in local.candidate.replaced)
    return (target.identity, *others)


def end_earlier(
    owner: WriterLock, decision: Decision, target: Target, local: Local
) -> bool:
    """Commit, at once, the end of this instance's gone record and volume cleanup.

    Return whether there was anything to commit. From here no later rental
    deletes a kept volume, even if adoption is interrupted. Records of other IDs
    stay until the new record is written, so their label is never unrecorded.
    """
    found = local.candidate
    returned = found.disposition is Disposition.RETURNED
    if not returned and not found.volumes:
        return False
    named = audit(target, decision.at) if local.recovery else None
    with installation(owner.root, owner) as tree, write(tree, decision, named) as db:
        if returned:
            check = TargetCheck(target.identity, target.kind, Presence.LIVE)
            remove_record(db, check)
        end_cleanups(db, target, decision.at)
    return True


def finish_disposals(owner: WriterLock, decision: Decision, target: Target) -> Decision:
    """Finish the instance's own host-key disposal and reread the stamp."""
    dispose(owner, decision.proof, target.identity, decision.at)
    return Decision(local_evidence(owner.root).observed, decision.proof, decision.at)


def dispose_replaced(
    owner: WriterLock, decision: Decision, target: Target, local: Local
) -> None:
    """Dispose of the host keys of the records which gave way, once recorded."""
    for ref in affected(target, local)[1:]:
        try:
            dispose(owner, decision.proof, ref, decision.at)
        except (StateError, OSError) as error:
            name = f"{ref.provider}:{ref.native_id}"
            message = (
                f"{error}. The instance is recorded; finish removing the old host "
                f"key with `forget --instance {name}`"
            )
            raise StateError(message) from error
