#!/usr/bin/env python3
# Forget the local record of one vanished resource, once shown and agreed.
"""Verify absence, ask, then verify again under the writer before settling."""

from typing import TYPE_CHECKING

from vast_engine.confirmation import confirmed
from vast_engine.destroy_disposal import dispose_pin
from vast_engine.destroy_recovery import require_interactive_answer
from vast_engine.destroy_send import Subject
from vast_engine.forget_absence import require_absent
from vast_engine.forget_recorded import has_record, recorded_lines, require_shown
from vast_engine.forgetting import ForgetDeclinedError, describe
from vast_engine.identity import ResourceId
from vast_engine.native_ids import native_text
from vast_engine.state.bindings import require_proof
from vast_engine.state.deletion_types import Presence, TargetCheck
from vast_engine.state.locks import writer
from vast_engine.state.operation_effects import Absence
from vast_engine.state.operation_handoff import settle
from vast_engine.state.operation_write import Decision
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence

if TYPE_CHECKING:
    from vast_engine.confirmation import Confirmation
    from vast_engine.identity import ResourceKind
    from vast_engine.state_access import StateAccess
    from vast_engine.vast_client import VastClient


def forget_record(
    client: VastClient,
    access: StateAccess,
    kind: ResourceKind,
    vast_id: int,
    confirmation: Confirmation,
) -> list[str]:
    """Discard the local record of one kind and number, and return what went.

    The account must not list it, before the prompt and again after it, since
    the writer is not held while somebody decides. Under the writer the
    answer must still stand: the same installation, the same record lines
    and the same verified account, or it is refused. Advance consent is
    refused while a restoration recovery is pending. The pin file of an
    instance is disposed of before anything else is done about it. When an
    interrupted forget left only a pin slot being removed, finishing that
    disposal is the whole discard.
    """
    proof = require_proof(access.verify())
    identity = ResourceId(proof.provider, native_text(vast_id))
    subject = Subject(identity, kind, vast_id)
    require_interactive_answer(access.root, subject, confirmation)
    require_absent(client, kind, vast_id)
    shown = recorded_lines(access.root, proof, identity, kind)
    lines = shown.lines
    action = f"forget what is recorded about {kind.value} {vast_id}"
    if not confirmed(action, describe(vast_id, lines), confirmation):
        raise ForgetDeclinedError
    with writer(access.root) as owner:
        require_interactive_answer(access.root, subject, confirmation)
        fresh = require_proof(access.verify())
        if (fresh.provider, fresh.account_id) != (proof.provider, proof.account_id):
            message = "The provider account changed since you answered; run it again"
            raise StateError(message)
        proof = fresh
        require_shown(owner.root, proof, (identity, kind), shown)
        dispose_pin(owner, proof, identity, kind, access.clock())
        require_absent(client, kind, vast_id)
        if has_record(owner.root, identity, kind):
            stamp = local_evidence(owner.root).observed
            decision = Decision(stamp, proof, access.clock())
            gone = TargetCheck(identity, kind, Presence.ABSENT)
            settle(owner, decision, Absence(gone, forget_confirmed=True))
            dispose_pin(owner, proof, identity, kind, access.clock())
    return lines
