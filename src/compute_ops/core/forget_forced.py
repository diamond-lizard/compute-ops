#!/usr/bin/env python3
# Discard an instance's records although a check of ordinary forgetting fails.
"""Only an interactive answer counts, and nothing is sent to the provider."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_binding import CHANGED
from compute_ops.core.forget_forced_apply import apply
from compute_ops.core.forget_forced_look import look
from compute_ops.core.forget_forced_question import question
from compute_ops.core.forget_listing import sought
from compute_ops.core.forget_outcome_text import ended
from compute_ops.core.forget_report import removed
from compute_ops.core.forgetting import ForgetDeclinedError
from compute_ops.core.recovery_permissions import ask, recovery_pending, require_answer
from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.bound_account import require_bound_account
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.deletion_port import Target
    from compute_ops.core.forget_listing import Listing
    from compute_ops.core.state_access import StateAccess


def forget_forced(
    port: Listing,
    access: StateAccess,
    target: Target,
    confirmation: Confirmation,
) -> list[str]:
    """Discard the records of one instance ID after an interactive answer.

    Advance consent and a missing terminal are refused before anything is looked
    up. The records and one complete listing are read before the question and
    again under the writer; a changed record or a problem the question did not
    show refuses. The instance is recorded as gone only if both listings omit
    every ID and label and the key sees every instance.
    """
    require_answer(confirmation, recovering=False)
    if target.kind is not ResourceKind.INSTANCE:
        message = "Only the records of an instance can be discarded this way"
        raise StateError(message)
    proof = require_proof(access.verify())
    if target.identity.provider != proof.provider:
        message = "That resource belongs to a different provider than the account"
        raise StateError(message)
    recovering = recovery_pending(access.root)
    require_bound_account(access.root, proof)
    shown = look(access.root, proof, target.identity, access.tool.command_name)
    before = sought(port, shown)
    action = f"force forgetting instance {target.qualified}"
    summary = question(shown, before)
    try:
        agreed = ask(action, summary, confirmation, recovering=recovering)
    except EOFError:
        agreed = False
    if not agreed:
        raise ForgetDeclinedError
    with writer(access.root) as owner:
        if recovery_pending(owner.root) != recovering:
            raise StateError(CHANGED)
        fresh = require_proof(access.verify())
        if (fresh.provider, fresh.account_id) != (proof.provider, proof.account_id):
            message = "The provider account changed since you answered; run it again"
            raise StateError(message)
        now = apply(owner, access, port, fresh, shown=shown, before=before)
    kept = [] if now.volume is None else [now.volume]
    return [*removed(now.records), *ended(now.records.provider, now.effects), *kept]
