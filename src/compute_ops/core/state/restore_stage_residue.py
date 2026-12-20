#!/usr/bin/env python3
# Track a reservation so a failed staging can remove or report what it left.
"""Delete only a stage proven ours; merely name any other new entry."""

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.layout_entries import STAGE
from compute_ops.core.state.publication_abandon import abandon
from compute_ops.core.state.publication_stage import reserve
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.publication_context import Destination
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.publication_stage import Stage


@dataclass(slots=True)
class Reserved:
    """The stage names seen before reserving and the stage once it is registered."""

    before: frozenset[str] | None = None
    stage: Stage | None = None


def _names(job: Publication) -> frozenset[str]:
    with os.scandir(job.root) as entries:
        return frozenset(e.name for e in entries if e.name.startswith(STAGE))


def reserve_tracked(
    job: Publication, destination: Destination, held: Reserved
) -> Stage:
    """Reserve a stage, remembering what existed so a half-made one is findable."""
    held.before = _names(job)
    held.stage = reserve(job, destination)
    return held.stage


def _report_new(
    job: Publication, before: frozenset[str], failure: BaseException
) -> None:
    """Name stage directories that appeared during a failed reservation, if any.

    The single exclusive writer makes them this attempt's, but they were never
    registered, so ownership is not proven and nothing is deleted.
    """
    try:
        new = sorted(_names(job) - before)
    except (StateError, OSError) as error:
        failure.add_note(f"Cannot check for an incomplete restore stage: {error}")
        return
    for name in new:
        path = job.guard.root / name
        failure.add_note(f"Possible incomplete restore stage left in place: {path}")


def release(job: Publication, held: Reserved, failure: BaseException) -> None:
    """Remove a provably owned stage; otherwise keep and report what is there.

    No failure here replaces the one being reported; it becomes a note.
    """
    stage = held.stage
    if stage is None:
        if held.before is not None:
            _report_new(job, held.before, failure)
        return
    try:
        abandon(job, stage.token, stage.inode)
    except (StateError, OSError) as cleanup:
        path = job.guard.root / stage.name
        failure.add_note(f"Incomplete restore stage retained at {path}: {cleanup}")
