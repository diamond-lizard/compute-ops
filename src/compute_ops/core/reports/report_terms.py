#!/usr/bin/env python3
# Read accepted terms for owned, recorded rows in one stamp-checked snapshot.
"""Terms are the original agreement; no current price ever replaces them."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.term_reads import accepted_terms
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from compute_ops.core.reports.report_types import ReportRow
    from compute_ops.core.state.transactions import Stamp


def with_terms(
    root: Path, observed: Stamp, rows: Sequence[ReportRow]
) -> tuple[ReportRow, ...]:
    """Attach accepted terms to owned, recorded rows, or refuse a changed frame.

    No snapshot is opened when no row is eligible. A manual record has no
    accepted terms, which stays unknown rather than zero.
    """
    chosen = {
        index: row.resource
        for index, row in enumerate(rows)
        if row.owned and row.resource is not None
    }
    if not chosen:
        return tuple(rows)
    with installation(root) as tree, snapshot(tree) as db:
        if stamp(db) != observed:
            message = "Installation or local evidence changed; refresh observations"
            raise StateError(message)
        quotes = {index: accepted_terms(db, item) for index, item in chosen.items()}
    return tuple(
        replace(row, terms=quotes[index]) if index in quotes else row
        for index, row in enumerate(rows)
    )
