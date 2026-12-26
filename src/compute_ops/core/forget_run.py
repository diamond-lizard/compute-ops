#!/usr/bin/env python3
# Forget the local record of one vanished resource, once shown and agreed.
"""Verify complete absence, ask, then verify again under the writer before settling."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import PresenceUnknownError
from compute_ops.core.destroy_binding import CHANGED
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.forget_question import agreed, kept
from compute_ops.core.forget_recorded import has_record, recorded_lines, require_shown
from compute_ops.core.forgetting import ForgetDeclinedError, StillOnAccountError
from compute_ops.core.key_sight import require_sight_kept
from compute_ops.core.recovery_permissions import refuse_advance
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.bound_account import require_bound_account
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_effects import Absence
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.deletion_port import Observer, Target
    from compute_ops.core.state_access import StateAccess


def require_absent(observer: Observer, target: Target) -> None:
    """Refuse unless a complete listing of this kind shows the target absent."""
    presence = observer.observe(target, inventory=True)
    if presence is Presence.LIVE:
        raise StillOnAccountError(target.kind.value, target.qualified)
    if presence is Presence.UNKNOWN:
        raise PresenceUnknownError(target)


def forget(
    observer: Observer,
    access: StateAccess,
    target: Target,
    confirmation: Confirmation,
) -> list[str]:
    """Discard the local record of one exact kind and ID, and return what went.

    The account must be shown not to list it, by a complete listing before the
    prompt and again after it, since the writer is not held while somebody
    decides. Unknown evidence refuses. Under the writer the answer must still
    stand: the same installation, the same record lines and the same verified
    account, or it is refused. While a restoration recovery is pending advance
    consent is refused before anything is looked up or shown, and only an
    interactive answer counts; recovery beginning or ending while it is asked
    voids the answer. Nothing at the provider is ever changed.

    Forgetting an unseen instance takes an interactive answer in any state. It
    records nothing as gone, ends the rental's automatic cleanup and keeps its
    volume, whose line is returned with what went.
    """
    proof = require_proof(access.verify())
    identity, kind = target.identity, target.kind
    if identity.provider != proof.provider:
        message = "That resource belongs to a different provider than the account"
        raise StateError(message)
    recovering = refuse_advance(access.root, confirmation)
    require_bound_account(access.root, proof)
    require_absent(observer, target)
    shown = recorded_lines(access.root, proof, identity, kind)
    command = access.tool.command_name
    if not agreed(shown, target, command, confirmation, recovering=recovering):
        raise ForgetDeclinedError
    with writer(access.root) as owner:
        if refuse_advance(owner.root, confirmation) != recovering:
            raise StateError(CHANGED)
        fresh = require_proof(access.verify())
        if (fresh.provider, fresh.account_id) != (proof.provider, proof.account_id):
            message = "The provider account changed since you answered; run it again"
            raise StateError(message)
        proof = fresh
        require_shown(owner.root, proof, (identity, kind), shown)
        require_sight_kept(kind, asked=not shown.warning, proof=proof)
        require_absent(observer, target)
        dispose_pin(owner, proof, identity, kind, access.clock())
        if has_record(owner.root, identity, kind):
            stamp = local_evidence(owner.root).observed
            decision = Decision(stamp, proof, access.clock())
            gone = TargetCheck(identity, kind, Presence.ABSENT)
            settle(owner, decision, Absence(gone, forget_confirmed=True))
            dispose_pin(owner, proof, identity, kind, access.clock())
    return [*shown.lines, *kept(shown, command)]
