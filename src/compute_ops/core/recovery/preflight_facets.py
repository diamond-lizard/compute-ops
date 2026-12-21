#!/usr/bin/env python3
# Read the small facets of one snapshot, keeping each failure scoped.
"""Stamp, bindings, unresolved volume deletes and the recovery gate."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.preflight_gap_types import GapSection
from compute_ops.core.recovery.preflight_gaps import READ_ERRORS
from compute_ops.core.recovery.preflight_rows import Row, built, rows_of
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError, verify_schema
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import nonempty_text

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.recovery.preflight_gaps import Gaps
    from compute_ops.core.state.recovery import Recovery
    from compute_ops.core.state.transactions import Stamp

_BINDINGS: Final = "SELECT provider, account_id FROM binding ORDER BY provider"


def catalog_ok(db: sqlite3.Connection, marker: str | None, gaps: Gaps) -> bool:
    """Gate every other read on the exact catalog and, if live, the marker.

    The schema is never interpreted when incompatible. A missing installation
    row is left to ``read_stamp``; a different installation ID is refused.
    """
    try:
        verify_schema(db)
        row = db.execute("SELECT installation_id FROM installation").fetchone()
        if marker is not None and row is not None and row[0] != marker:
            message = "Database differs from the active installation marker"
            raise StateError(message)
    except READ_ERRORS as error:
        gaps.add(GapSection.INSTALLATION, error)
        return False
    return True


def read_stamp(db: sqlite3.Connection, gaps: Gaps) -> Stamp | None:
    """Read the stamp; a missing primary binding leaves the rest readable."""
    try:
        return stamp(db)
    except READ_ERRORS as error:
        gaps.add(GapSection.INSTALLATION, error)
        return None


def read_recovery(db: sqlite3.Connection, gaps: Gaps) -> Recovery | None:
    """Read the pending gate, or None with a gap when it cannot be read."""
    try:
        return pending_recovery(db)
    except READ_ERRORS as error:
        gaps.add(GapSection.RECOVERY, error)
        return None


def _binding(row: Row) -> tuple[str, str]:
    return nonempty_text(row[0], "provider"), nonempty_text(row[1], "account ID")


def read_bindings(db: sqlite3.Connection, gaps: Gaps) -> tuple[tuple[str, str], ...]:
    """Read each provider's bound account."""
    rows = rows_of(db, _BINDINGS, GapSection.BINDINGS, gaps)
    return built(rows, _binding, GapSection.BINDINGS, gaps)
