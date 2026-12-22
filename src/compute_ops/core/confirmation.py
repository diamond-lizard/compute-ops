"""Asking the operator to confirm something that costs money or destroys work.

Confirmation can always be given in advance, because an unattended run must
remain possible. When it has not been, and nothing is attached to standard input
to ask, the answer is a refusal rather than a prompt: a program waiting forever
at an unread prompt is worse than one that stops and says what it needed.

This is only ever a confirmation, never a veto. What the operator confirms is
carried out, including something a more opinionated tool would have refused.
"""

import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import TextIO

AFFIRMATIVE = frozenset({"y", "yes"})
PROMPT = "Type 'yes' to go ahead, anything else to stop: "

Asker = Callable[[str], str]


@dataclass(frozen=True)
class Confirmation:
    """How this particular invocation confirms things.

    The streams are ordinary arguments so that a test can supply its own, and
    so that nothing here has to reach for a global to find out whether anybody
    is watching.
    """

    given_in_advance: bool = False
    ask: Asker = input
    output: TextIO | None = None
    input_stream: TextIO | None = None


class ConfirmationRequiredError(Exception):
    """Raised when confirmation was needed, could not be asked for, and was absent."""

    def __init__(self, action: str, *, recovering: bool = False) -> None:
        """Record what would have needed confirming; recovery cannot be advance."""
        self.action = action
        message = (
            f"this would {action}, and standard input is not a terminal, so "
            f"there is nobody to ask. Give confirmation in advance if this is "
            f"what you want"
        )
        if recovering:
            message = (
                f"this would {action}. Restoration recovery is active, so "
                f"advance consent is not accepted and there is nobody to ask: "
                f"run it at a terminal, or through an interactive asker"
            )
        super().__init__(message)


def confirmed(action: str, summary: str, confirmation: Confirmation) -> bool:
    """Return whether to go ahead, having shown what going ahead means.

    The summary is shown even when confirmation was given in advance, so that an
    unattended run still leaves a record of exactly what was agreed to.
    """
    show(summary, confirmation.output)
    if confirmation.given_in_advance:
        return True
    if not is_interactive(confirmation.input_stream):
        raise ConfirmationRequiredError(action)
    return confirmation.ask(PROMPT).strip().lower() in AFFIRMATIVE


def show(summary: str, output: TextIO | None) -> None:
    """Print what is about to happen, where diagnostics belong."""
    print(summary, file=output if output is not None else sys.stderr, flush=True)


def is_interactive(input_stream: TextIO | None) -> bool:
    """Return whether there is somebody at a terminal to answer a question."""
    stream = input_stream if input_stream is not None else sys.stdin
    return stream.isatty()


def can_ask(confirmation: Confirmation) -> bool:
    """Return whether somebody can be asked: a terminal, or an injected asker."""
    return confirmation.ask is not input or is_interactive(confirmation.input_stream)
