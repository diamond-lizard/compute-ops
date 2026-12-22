#!/usr/bin/env python3
# Describe what a pending deletion has already spent, for the operator's answer.
"""Durable tries, uncertain outcomes and what a repeat of the command could send."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.deletions import pending_for

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletion_types import TargetCheck

REPEAT_HERE = (
    "A rental or a recovery assessment never resumes this deletion; repeat this "
    "command to continue it."
)


@dataclass(frozen=True, slots=True)
class Progress:
    """What the pending deletion for one target has spent of its original budget."""

    max_tries: int
    spent: int
    uncertain: int
    in_flight: bool

    @property
    def remaining(self) -> int:
        """Return the tries left; one still in flight counts as spent."""
        return self.max_tries - self.spent


def read_progress(db: sqlite3.Connection, probe: TargetCheck) -> Progress | None:
    """Return the pending deletion's durable progress, or None without one."""
    intent = pending_for(db, probe)
    if intent is None:
        return None
    uncertain = db.execute(
        "SELECT count(*) FROM delete_try WHERE delete_id = ? AND outcome = 'uncertain'",
        (intent.delete_id,),
    ).fetchone()[0]
    return Progress(intent.budget.max_tries, intent.spent, uncertain, intent.in_flight)


def progress_lines(progress: Progress | None) -> list[str]:
    """Say what earlier dispatches cost, and what an agreed repeat could still do."""
    if progress is None or progress.spent == 0:
        return []
    lines = [
        (
            f"  Earlier sends for this deletion: {progress.spent} of "
            f"{progress.max_tries} tries used, {progress.remaining} remaining."
        )
    ]
    if progress.uncertain:
        lines.append(
            f"  {progress.uncertain} earlier send(s) have an uncertain outcome "
            "and may still have taken effect."
        )
    if progress.in_flight:
        lines.append(
            "  The last send was interrupted before its outcome was known; it "
            "counts as used."
        )
    if progress.remaining == 0:
        lines.append("  No tries remain, so agreeing sends nothing more.")
    return lines
