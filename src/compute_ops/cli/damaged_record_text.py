#!/usr/bin/env python3
# Imported by the resource command runners to word refusals over damaged records.
"""Advise only the provider's console: a command would fail on the same record."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from compute_ops.types import Target


def unfinishable(error: Exception, target: Target) -> str:
    """Say what may still bill when a destroy meets a damaged record."""
    name = f"{target.kind.value} {target.qualified}"
    return (
        f"{line_safe(error)}. compute-ops cannot finish this because the record "
        f"is damaged. The {name} may still exist and be billing. Check it in the "
        "Vast console, and destroy it there if you do not need it."
    )


def database_failure(error: sqlite3.Error) -> str:
    """Word a failed state database operation, plainly for disagreeing records."""
    code = getattr(error, "sqlite_errorcode", None)
    if (
        isinstance(error, sqlite3.IntegrityError)
        and code == sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY
    ):
        return (
            "The saved records do not fit together, so this change was not saved. "
            "Check the Vast console for resources that may be billing."
        )
    return f"State database operation failed: {line_safe(error)}"
