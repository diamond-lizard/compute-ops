#!/usr/bin/env python3
# Apply one confirmation policy to every action restoration recovery permits.
"""A fresh interactive answer: never advance consent, an absent answer or EOF."""

from typing import TYPE_CHECKING

from compute_ops.core.confirmation import (
    AFFIRMATIVE,
    PROMPT,
    ConfirmationRequiredError,
    can_ask,
    confirmed,
    is_interactive,
    show,
)
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.recovery_delete import ADVANCE_REFUSED
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.confirmation import Confirmation

NEEDS_ANSWER = "An interactive answer is needed here, not advance consent"
WARNING = (
    "Restoration recovery is active. This is a new decision, made now and "
    "separately from anything restored, and it does not complete recovery."
)


def recovery_pending(root: Path) -> bool:
    """Return whether a restoration recovery is pending, read without a writer."""
    with installation(root) as tree, snapshot(tree) as db:
        return pending_recovery(db) is not None


def refuse_advance(root: Path, confirmation: Confirmation) -> bool:
    """Return whether recovery is pending, refusing advance consent if it is."""
    recovering = recovery_pending(root)
    if recovering and confirmation.given_in_advance:
        raise StateError(ADVANCE_REFUSED)
    return recovering


def require_answer(confirmation: Confirmation, *, recovering: bool) -> None:
    """Refuse advance consent, or no way to ask, where only an answer will do.

    Outside recovery that means a terminal; during recovery an injected asker
    is enough as well.
    """
    reachable = (
        can_ask(confirmation)
        if recovering
        else is_interactive(confirmation.input_stream)
    )
    if confirmation.given_in_advance or not reachable:
        raise StateError(NEEDS_ANSWER)


def ask(
    action: str, summary: str, confirmation: Confirmation, *, recovering: bool
) -> bool:
    """Return whether the operator agreed, having been shown what that means.

    Outside recovery this is the ordinary confirmation. During recovery advance
    consent is refused before anything is shown; the answer must come from a
    terminal or an injected asker, and no answer at all (end of input included)
    is a refusal to proceed rather than a prompt left waiting.
    """
    if not recovering:
        return confirmed(action, summary, confirmation)
    if confirmation.given_in_advance:
        raise StateError(ADVANCE_REFUSED)
    show(f"{WARNING}\n{summary}", confirmation.output)
    if not can_ask(confirmation):
        raise ConfirmationRequiredError(action, recovering=True)
    try:
        answer = confirmation.ask(PROMPT)
    except EOFError:
        return False
    return answer.strip().lower() in AFFIRMATIVE
