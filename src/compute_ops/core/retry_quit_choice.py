#!/usr/bin/env python3
# Ask the operator whether to retry or quit an unresolved failed instance.
"""A terminal answer chooses; no advance consent, chat reply or default applies."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, TextIO

from compute_ops.core.confirmation import Asker, is_interactive, show
from compute_ops.core.state.release_evidence import ReleaseReason

if TYPE_CHECKING:
    from compute_ops.core.retry_quit_state import Ticket
    from compute_ops.core.state.attempts import Attempt

PROMPT = "Type 'retry' to start over, 'quit' to give up, anything else to wait: "
_WORDS = {"retry": ReleaseReason.RETRY, "quit": ReleaseReason.QUIT}


class Disposition(StrEnum):
    """What the operator's answer settled."""

    RETRY = "retry"
    QUIT = "quit"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True, slots=True)
class Terminal:
    """The injected asker and streams; the default is the process terminal."""

    ask: Asker = input
    output: TextIO | None = None
    input_stream: TextIO | None = None

    @property
    def interactive(self) -> bool:
        """Say whether somebody is at a terminal to answer."""
        return is_interactive(self.input_stream)


@dataclass(frozen=True, slots=True)
class Outcome:
    """The settled choice; a retry only asks the caller to start a fresh preview."""

    disposition: Disposition
    attempt_id: str
    label: str
    report: str

    @property
    def fresh_preview_required(self) -> bool:
        """Say whether the caller must start a new preview before spending."""
        return self.disposition is Disposition.RETRY


def unresolved(ticket: Ticket, command: str) -> Outcome:
    """Leave the attempt untouched and name the deliberate way to release it."""
    report = (
        f"Rental attempt {ticket.attempt_id} (label {ticket.label}) stays "
        f"unresolved and may still bill. Choose again later, or release it "
        f"deliberately with `{command} forget --rental-attempt {ticket.attempt_id}`."
    )
    return Outcome(Disposition.UNRESOLVED, ticket.attempt_id, ticket.label, report)


def describe(attempt: Attempt) -> str:
    """Warn that a released request may still succeed later and bill."""
    return (
        f"Rental attempt {attempt.attempt_id}: cleanup found no {attempt.provider} "
        f"instance labelled {attempt.label}, but the unconfirmed create request may "
        f"still succeed later and bill. Nothing is destroyed."
    )


def choose(terminal: Terminal, summary: str) -> ReleaseReason | None:
    """Show and read an exact word; anything else, or no way to ask, waits."""
    try:
        show(summary, terminal.output)
        answer = terminal.ask(PROMPT)
    except EOFError, OSError, ValueError:
        return None
    return _WORDS.get(answer.strip().lower())


def settled(reason: ReleaseReason, attempt: Attempt, account_id: str) -> Outcome:
    """Report a released attempt; quit names the label and account to check."""
    kept = f"Rental attempt {attempt.attempt_id} (label {attempt.label}) was released."
    if reason is ReleaseReason.RETRY:
        report = (
            f"{kept} No new request was sent; start a fresh preview. "
            f"The earlier request may still succeed and bill."
        )
        disposition = Disposition.RETRY
    else:
        where = f"{attempt.provider} account {account_id}"
        report = f"{kept} Check {where} for label {attempt.label}; it may still bill."
        disposition = Disposition.QUIT
    return Outcome(disposition, attempt.attempt_id, attempt.label, report)
