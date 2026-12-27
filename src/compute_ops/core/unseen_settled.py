#!/usr/bin/env python3
# Imported wherever an instance never shown is seen or settled after all.
"""Save the sighting or the settlement first; the one notice follows it."""

from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.send_first import note_listed
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.unseen_instances import unseen_instance
from compute_ops.core.stderr_line import warn_on_stderr
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.progress_preference import ProgressPreference
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.operation_effects import Absence, Recheck
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


def note_shown(
    owner: WriterLock, proof: VerifiedAccount, identity: ResourceId, at: int
) -> None:
    """Record that a read under ``proof`` returned this instance.

    While a restoration recovery is pending the write is audited as an outcome.
    """
    decision = Decision(local_evidence(owner.root).observed, proof, at)
    check = TargetCheck(identity, ResourceKind.INSTANCE, Presence.LIVE)
    with installation(owner.root, owner) as tree:
        with snapshot(tree) as db:
            audit = decision.resolution(db, check, Action.OUTCOME)
        with write(tree, decision, audit) as db:
            note_listed(db, check, at)


def settle_saying(
    owner: WriterLock,
    decision: Decision,
    effect: Absence | Recheck,
    progress: ProgressPreference | None,
    *,
    continue_cleanup: bool = False,
) -> None:
    """Settle an absence and, for an instance never shown, then say so.

    The caller has established that ``effect`` settles its target.
    """
    target = effect.target
    with installation(owner.root) as tree, snapshot(tree) as db:
        unseen = unseen_instance(db, target.identity, target.kind)
    settle(owner, decision, effect, continue_cleanup=continue_cleanup)
    if unseen is None:
        return
    notice = (
        f"The provider never showed {unseen}. Its delete was acknowledged and the "
        "complete list does not have it, so it is taken to be deleted. If it "
        "appears later, new rentals stop and name it."
    )
    warn_on_stderr(notice, None if progress is None else progress.stream)
