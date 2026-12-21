#!/usr/bin/env python3
# Ask for the charge acknowledgement outside the writer, then recheck it under it.
"""Only a terminal answer acknowledges; advance consent and elapsed time never do."""

from typing import TYPE_CHECKING

from compute_ops.core.confirmation import AFFIRMATIVE, show
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import destroy_command, what
from compute_ops.core.rental_charge_review import assess
from compute_ops.core.retry_quit import require_idle
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import ExposureReview
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.rental_charge_observe import Seen
    from compute_ops.core.rental_charge_review import Assessment, Request
    from compute_ops.core.retry_quit_choice import Terminal
    from compute_ops.core.state.exposure import ExposureScope, Rate
    from compute_ops.core.state.locks import WriterLock

PROMPT = "Type 'yes' to rent despite these charges, anything else to stop: "
STALE = "Outstanding charges changed since you acknowledged them; run it again"
MISSING = "Acknowledge the outstanding charges before spending again"
SCOPE = "Saying yes covers these rates and uncertainties only, not time or deletion."


def _rate(word: str, rate: Rate | None) -> str:
    if rate is None:
        return f"{word} rate unknown"
    return f"{word} rate {rate.amount} {rate.currency}/{rate.unit}"


def _line(item: Seen, command: str) -> str:
    fact = item.fact
    target = Target(fact.identity, fact.kind)
    price = f"{_rate('current', item.rate)}, {_rate('accepted', fact.accepted)}"
    label = "" if fact.label is None else f" (label {fact.label})"
    last = f"deletion {fact.outcome or 'not recorded'}"
    last += f", last reply {fact.reason}" if fact.reason else ""
    steps = f"check it, or destroy it deliberately: {destroy_command(target, command)}"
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
        lines.extend(
            [title, *(_line(item, command) for item in found)] if found else []
        )
    return "\n".join([*lines, SCOPE])


def acknowledge(
    terminal: Terminal, assessment: Assessment, command: str
) -> ExposureScope | None:
    """Ask once, with no writer held; yes returns exactly the scope shown.

    Nothing outstanding asks nothing. A held writer refuses before any prompt;
    no terminal, end of input or any other answer acknowledges nothing.
    """
    if not assessment.items:
        return None
    require_idle(assessment.access.root)
    show(describe(assessment, command), terminal.output)
    if not terminal.interactive:
        show("Nobody can answer here; run it again at a terminal.", terminal.output)
        return None
    try:
        answer = terminal.ask(PROMPT)
    except EOFError:
        return None
    return assessment.scope if answer.strip().lower() in AFFIRMATIVE else None


def revalidate(
    owner: WriterLock, req: Request, acknowledged: ExposureScope | None
) -> ExposureReview | None:
    """Assess again under the writer; any difference from the answer refuses.

    Equality covers revision, account, rental, targets, evidence and rates.
    Elapsed time alone changes nothing. None means nothing is outstanding.
    """
    found = assess(owner, req)
    if not found.items:
        if acknowledged is not None:
            raise StateError(STALE)
        return None
    if acknowledged is None or acknowledged != found.scope:
        raise StateError(MISSING if acknowledged is None else STALE)
    return ExposureReview(found.scope, acknowledged, found.others)
