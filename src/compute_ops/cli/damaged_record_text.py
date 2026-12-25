#!/usr/bin/env python3
# Imported by the command runners to word refusals over damaged records.
"""Advise only the provider's console: a command would fail on the same record."""

import sqlite3
from typing import TYPE_CHECKING, Final

from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from compute_ops.types import Target

RECOVERY_STOPPED: Final = (
    "Resuming will stop at the same record. The restored state stays installed "
    "and new rentals stay blocked. Check the Vast console for resources that "
    "may be billing."
)
_UNSAVED: Final = "The saved records do not fit together, so this change was not saved"
_CHECK: Final = "Check the Vast console for resources that may be billing."


def unfinishable(error: Exception, target: Target) -> str:
    """Say what may still bill when a destroy meets a damaged record."""
    name = f"{target.kind.value} {target.qualified}"
    return (
        f"{line_safe(error)}. compute-ops cannot finish this because the record "
        f"is damaged. The {name} may still exist and be billing. Check it in the "
        "Vast console, and destroy it there if you do not need it."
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
