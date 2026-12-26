#!/usr/bin/env python3
# Destroy one exact target through a narrow port, once it has been shown and agreed.
"""Confirm outside the writer, then charge, send and settle under one writer."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_binding import CROSSED, require_bound, require_read
from compute_ops.core.destroy_delete import delete
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.destroy_gone import TargetGoneError, is_gone
from compute_ops.core.destroy_recheck import closes_acknowledged, looked, shown_again
from compute_ops.core.destroy_tries import Tries
from compute_ops.core.destruction import require_agreement
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Absence
from compute_ops.core.state.schema import StateError
from compute_ops.core.unseen_settled import note_shown, settle_saying
from compute_ops.core.volume_instance import require_free

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.deletion_port import DeletionPort, Target
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.state.deletion_types import DeleteBudget
    from compute_ops.core.state_access import StateAccess


@dataclass(frozen=True, slots=True)
class Plan:
    """How it is agreed to and paced; a budget of None never begins a deletion."""

    confirmation: Confirmation
    budget: DeleteBudget | None
    sleep: Callable[[float], None]


def destroy(
    port: DeletionPort,
    access: StateAccess,
    target: Target,
    preview: DestructionPreview,
    plan: Plan,
) -> bool:
    """Destroy one target, disposing of its pin file first and again after.

    Return True where this run sent nothing because the instance of an earlier
    acknowledged delete was already gone. Nothing is sent unless the preview was
    read for exactly this target and account, confirmed, verified under the
    writer and still listed, and the answer must still stand for the
    installation and recorded facts it was read from. Under a pending recovery
    it must be interactive, is refused before anything is shown if given in
    advance, and must match the preview's reading.
    A target shown as gone has its pending deletion closed, only on evidence
    from a complete listing, without any send, and is then reported gone, except
    one whose delete was acknowledged, which is settled as deleted.
    An acknowledged instance delete is otherwise followed by listing reads and
    raises ``AcknowledgedError`` unless one omits the instance.
    Evidence that is unknown sends nothing and changes nothing. An unseen
    instance is sent to even when unlisted; it raises ``UnseenPendingError``
    unless a read shows it, or its acknowledged delete is followed by a listing
    without it under a key which sees every instance. A failed rental's instance
    whose delete was never answered is likewise sent to when shown as unlisted.
    """
    seen = require_read(preview)
    if (seen.identity, seen.kind) != (target.identity, target.kind):
        raise StateError(CROSSED)
    if not preview.absent:
        require_free(access.root, port, target, unsettled_only=True)
    require_agreement(preview, plan.confirmation)
    with writer(access.root) as owner:
        proof = require_proof(access.verify())
        require_bound(access.root, proof, target, preview)
        unsure = preview.unlisted or seen.acknowledged
        check = looked(port, target, preview, unsure=unsure)
        if shown_again(preview, check):
            note_shown(owner, proof, target.identity, access.clock())
        closing = closes_acknowledged(preview, check, proof)
        try:
            gone = not closing and is_gone(target, preview, check, proof)
        except TargetGoneError:
            # A missing exact read can reach here; only finish a disposal begun earlier.
            dispose_pin(owner, proof, target.identity, target.kind, access.clock())
            raise
        dispose_pin(owner, proof, target.identity, target.kind, access.clock())
        tries = Tries(port, access, owner, proof, target, plan.budget, plan.sleep)
        if closing:
            settle_saying(owner, tries.decision(), Absence(check), None)
        else:
            require_free(owner.root, port, target, unsettled_only=True)
            closing = delete(tries, check, preview, plan.confirmation)
        dispose_pin(owner, proof, target.identity, target.kind, access.clock())
        if gone:
            raise TargetGoneError.unlisted(target, proof, closed=True)
        return closing
