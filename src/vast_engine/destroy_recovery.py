#!/usr/bin/env python3
# Open a destruction's deletion, honouring a pending restoration recovery.
"""Recovery needs an interactive answer, refused before the writer is taken."""

from dataclasses import replace
from typing import TYPE_CHECKING

from vast_engine.state.database import snapshot
from vast_engine.state.delete_intent import Consent
from vast_engine.state.deletion_types import Presence, TargetCheck
from vast_engine.state.deletions import Deletion, pending_for
from vast_engine.state.installation import installation
from vast_engine.state.operation_write import renew_consent
from vast_engine.state.operations import begin, resume
from vast_engine.state.recovery import pending_recovery
from vast_engine.state.recovery_delete import require_interactive
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.confirmation import Confirmation
    from vast_engine.destroy_send import Subject
    from vast_engine.destroy_tries import Tries
    from vast_engine.state.transactions import Stamp


def require_interactive_answer(
    root: Path, subject: Subject, confirmation: Confirmation
) -> None:
    """Refuse consent given in advance when a restoration recovery is pending.

    Read in one shared snapshot with no writer held; an interactive answer, or
    no pending recovery, passes.
    """
    if not confirmation.given_in_advance:
        return
    probe = TargetCheck(subject.identity, subject.kind, Presence.UNKNOWN)
    with installation(root) as tree, snapshot(tree) as db:
        require_interactive(db, probe)


def start(
    tries: Tries,
    check: TargetCheck,
    seen: Stamp | None,
    confirmation: Confirmation,
) -> tuple[Deletion, TargetCheck]:
    """Open the deletion, or continue the pending one with its own budget.

    While a restoration recovery is pending the answer must have been
    interactive and given against the recovery the preview showed: advance
    consent, or a stamp that differs from the previewed one (a restore that
    landed while the operator was asked, or a pending disposal finished
    earlier in the same run) is refused, before anything is recorded or sent;
    run the command again. The check carries the stamp the answer was bound
    to and is returned for every later charge. A pending deletion is resumed
    and its consent renewed, unless a try is still in flight: that one is
    reconciled first.
    """
    owner = tries.owner
    with installation(owner.root) as tree, snapshot(tree) as db:
        pending = pending_for(db, check)
        recovering = pending_recovery(db) is not None
        if recovering and confirmation.given_in_advance:
            require_interactive(db, check)
    choice = tries.decision()
    if recovering:
        if seen != choice.expected:
            message = (
                "Local state changed since you answered; run the command "
                "again to be asked afresh"
            )
            raise StateError(message)
        check = replace(check, interactive_at=seen)
    if pending is not None:
        resume(owner, choice, pending.op_id)
        if recovering and not pending.in_flight:
            renew_consent(owner, choice, pending, check)
        return pending, check
    started = begin(owner, choice, Consent(check, tries.budget, confirmed=True))
    if not isinstance(started, Deletion):
        message = "Expected a deletion"
        raise StateError(message)
    return started, check
