#!/usr/bin/env python3
# Imported by the command runners to word refusals over damaged records.
"""Advise only the provider's console: a command would fail on the same record."""

import sqlite3
from typing import TYPE_CHECKING, Final

from compute_ops.core.destroy_damage import DestroyDamagedError
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.delete_evidence import Reply

if TYPE_CHECKING:
    from compute_ops.types import Target

RECOVERY_STOPPED: Final = (
    "Resuming will stop at the same record. The restored state stays installed "
    "and new rentals stay blocked. Check the Vast console for resources that "
    "may be billing."
)
_UNSAVED: Final = "The saved records do not fit together, so this change was not saved"
_CHECK: Final = "Check the Vast console for resources that may be billing."
_ANSWERS: Final = {
    Reply.DELETED: "and the provider acknowledged {it}",
    Reply.REFUSED: "and the provider refused {it}",
    Reply.NOT_FOUND: "and the provider answered {it} by finding no such {kind}",
    Reply.UNKNOWN: "but no usable answer to {it} came back",
}


def _sent(error: Exception, kind: str) -> str:
    """Say what this run sent to delete the target and what came back."""
    replies = error.replies if isinstance(error, DestroyDamagedError) else ()
    if not replies:
        return "This run sent no delete."
    count, last = len(replies), replies[-1]
    if last is None:  # Only the newest delete can be without an answer.
        if count == 1:
            return "This run may have sent a delete, but no answer to it was recorded."
        earlier = "a delete" if count == 2 else f"{count - 1} deletes"  # noqa: PLR2004
        return (
            f"This run sent {earlier} and may have sent one more, for which no "
            "answer was recorded."
        )
    lead, it = "sent a delete", "it"
    if count > 1:
        lead, it = f"sent {count} deletes", "the last one"
    return f"This run {lead}, {_ANSWERS[last].format(it=it, kind=kind)}."


def unfinishable(error: Exception, target: Target) -> str:
    """Say what may still bill when a destroy meets a damaged record."""
    name = f"{target.kind.value} {target.qualified}"
    return (
        f"{line_safe(error)}. {_sent(error, target.kind.value)} compute-ops could "
        f"not finish this because the record is damaged. The {name} may still "
        "exist and be billing. Check it in the Vast console, and destroy it there "
        "if you do not need it."
    )


def database_failure(error: sqlite3.Error) -> str:
    """Word a failed state database operation, plainly for disagreeing records.

    A guard of the state's own keeps its text, so that the cause is not lost.
    """
    if isinstance(error, sqlite3.IntegrityError):
        code = error.sqlite_errorcode
        if code == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY:
            return f"{_UNSAVED}. {_CHECK}"
        if code == sqlite3.SQLITE_CONSTRAINT_TRIGGER:
            return f"{_UNSAVED} ({line_safe(error)}). {_CHECK}"
    return f"State database operation failed: {line_safe(error)}"
