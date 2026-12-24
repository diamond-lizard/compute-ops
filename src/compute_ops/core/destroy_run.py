#!/usr/bin/env python3
# Destroy one exact target through a narrow port, once it has been shown and agreed.
"""Confirm outside the writer, then charge, send and settle under one writer."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_binding import CROSSED, require_bound, require_read
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.destroy_gone import TargetGoneError, is_gone, known
from compute_ops.core.destroy_recovery import start
from compute_ops.core.destroy_spend import spend
from compute_ops.core.destroy_tries import Tries
from compute_ops.core.destruction import require_agreement
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.deletion_port import DeletionPort, Target
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.state.deletion_types import DeleteBudget
    from compute_ops.core.state_access import StateAccess


@dataclass(frozen=True, slots=True)
class Plan:
    """How this destruction is agreed to, budgeted and paced.

    A budget of None only resumes a pending deletion and never begins one.
    """

    confirmation: Confirmation
    budget: DeleteBudget | None
    sleep: Callable[[float], None]


def destroy(
    port: DeletionPort,
    access: StateAccess,
    target: Target,
    preview: DestructionPreview,
    plan: Plan,
) -> None:
    """Destroy one target, disposing of its pin file first and again after.

    Nothing is sent unless the preview was read for exactly this target and
    account, confirmed, verified under the writer and still listed, and the
    answer must still stand for the installation and recorded facts it was read
    from. Under a pending recovery it must be interactive, is refused before
    anything is shown if given in advance, and must match the preview's reading.
    A target shown as gone has its pending deletion closed, only on evidence
    from a complete listing, without any send, and is then reported gone.
    Evidence that is unknown sends nothing and changes nothing. An unseen
    instance is sent to even when unlisted, and raises ``UnseenPendingError``
    unless a read shows it.
    """
    seen = require_read(preview)
    if (seen.identity, seen.kind) != (target.identity, target.kind):
        raise StateError(CROSSED)
    require_agreement(preview, plan.confirmation)
    with writer(access.root) as owner:
        proof = require_proof(access.verify())
        require_bound(access.root, proof, target, preview)
        check = known(target, port.observe(target, inventory=preview.absent))
        if preview.unlisted and check.presence is Presence.ABSENT:
            check = known(target, port.observe(target, inventory=True))
        try:
            gone = is_gone(target, preview, check)
        except TargetGoneError:
            # A missing exact read can reach here; only finish a disposal begun earlier.
            dispose_pin(owner, proof, target.identity, target.kind, access.clock())
            raise
        dispose_pin(owner, proof, target.identity, target.kind, access.clock())
        tries = Tries(port, access, owner, proof, target, plan.budget, plan.sleep)
        intent, check = start(tries, check, preview.recovery, plan.confirmation)
        try:
            spend(tries, intent, check, closing=preview.absent)
        finally:
            tries.release(intent.op_id)
        dispose_pin(owner, proof, target.identity, target.kind, access.clock())
        if gone:
            raise TargetGoneError(target, closed=True)
