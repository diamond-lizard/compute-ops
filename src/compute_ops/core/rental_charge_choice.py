#!/usr/bin/env python3
# Ask for the charge acknowledgement outside the writer, then recheck it under it.
"""Only a terminal answer acknowledges; advance consent and elapsed time never do."""

from typing import TYPE_CHECKING

from compute_ops.core.confirmation import AFFIRMATIVE, show
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import what
from compute_ops.core.retry_quit import require_idle
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import ExposureReview, Rate
from compute_ops.core.state.schema import StateError
from compute_ops.core.volume_order_text import any_user_command

if TYPE_CHECKING:
    from compute_ops.core.rental_charge_observe import Seen
    from compute_ops.core.rental_charge_review import Assessment
    from compute_ops.core.retry_quit_choice import Terminal
    from compute_ops.core.state.exposure import ExposureScope

PROMPT = "Type 'yes' to rent despite these charges, anything else to stop: "
STALE = "outstanding charges or local state changed since the preview"
MISSING = "Outstanding charges were not acknowledged"
SCOPE = "Saying yes covers these rates and uncertainties only, not time or deletion."


class UnacknowledgedError(StateError):
    """Charges are outstanding and nobody acknowledged them."""


def _rate(word: str, rate: Rate | str | None) -> str:
    if isinstance(rate, Rate):
        rate = f"{rate.amount} {rate.currency}/{rate.unit}"
    return f"{word} rate {rate or 'unknown'}"


def _line(item: Seen, command: str) -> str:
    fact = item.fact
    target = Target(fact.identity, fact.kind)
    price = f"{_rate('current', item.rate)}, {_rate('accepted', fact.accepted)}"
    label = "" if fact.label is None else f" (label {fact.label})"
    last = f"deletion {fact.outcome or 'not recorded'}"
    if fact.outcome == "exhausted" and fact.reason == "deleted":
        last = "deletion acknowledged, not confirmed by a listing, not sent again"
    last += f", last reply {fact.reason}" if fact.reason else ""
    steps = f"check it, or destroy it deliberately: {any_user_command(target, command)}"
    return f"  {what(target)}{label}: {last}; {price}\n    {steps}"


def describe(assessment: Assessment, command: str) -> str:
    """List live targets and inconclusive ones separately; both may still bill."""
    groups = (
        ("Still on the account:", Presence.LIVE),
        ("Could not be read conclusively, so they may still bill:", Presence.UNKNOWN),
    )
    lines = ["Outstanding charges are not covered by consenting to a rental."]
    for title, presence in groups:
        found = [i for i in assessment.items if i.presence is presence]
        if found:
            lines += [title, *(_line(item, command) for item in found)]
    return "\n".join([*lines, SCOPE])


def acknowledge(
    terminal: Terminal, assessment: Assessment, command: str
) -> ExposureScope | None:
    """Ask once, with no writer held; yes returns exactly the scope shown.

    Nothing outstanding asks nothing. A held writer refuses before any prompt; no
    terminal, a question which cannot be shown or any other answer acknowledges
    nothing.
    """
    if not assessment.items:
        return None
    require_idle(assessment.access.root)
    question = describe(assessment, command)
    try:
        show(question, terminal.output)
        if not terminal.interactive:
            show("Nobody can answer here; run it again at a terminal.", terminal.output)
            return None
        answer = terminal.ask(PROMPT)
    except EOFError, OSError, ValueError:
        return None
    return assessment.scope if answer.strip().lower() in AFFIRMATIVE else None


def confirm(
    found: Assessment, shown: ExposureScope, acknowledged: ExposureScope | None
) -> ExposureReview | None:
    """Refuse any difference from what was shown; None means nothing outstanding."""
    if found.scope != shown or acknowledged not in (None, shown):
        raise StateError(STALE)
    if not found.items:
        return None
    if acknowledged is None:
        raise UnacknowledgedError(MISSING)
    return ExposureReview(found.scope, acknowledged, found.others)
