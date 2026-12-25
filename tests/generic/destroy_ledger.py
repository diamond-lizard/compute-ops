#!/usr/bin/env python3
# Read back what a disposable root records about resources and deletions.
"""Plain reads of the installation, with no writer held and nothing changed."""

from typing import TYPE_CHECKING

from state_fixtures import viewed

if TYPE_CHECKING:
    from destroy_support import Site


def recorded(place: Site) -> tuple[tuple[str, str], ...]:
    """List the kind and native ID of every resource still on record."""
    with viewed(place.bound.root) as db:
        rows = db.execute("SELECT kind, native_id FROM resource ORDER BY 1, 2")
        return tuple((row[0], row[1]) for row in rows)


def deletions(place: Site) -> tuple[tuple[str, str, str], ...]:
    """List the kind, native ID and outcome of every deletion instruction."""
    with viewed(place.bound.root) as db:
        rows = db.execute("SELECT kind, native_id, outcome FROM deletion ORDER BY 1")
        return tuple((row[0], row[1], row[2]) for row in rows)


def try_replies(place: Site) -> tuple[str, ...]:
    """List the reply recorded for every charged try, oldest first.

    The charge revision gives the order, so no clock is relied on. A restore
    restarts revisions: tries charged on both sides of one are not ordered.
    """
    with viewed(place.bound.root) as db:
        sql = "SELECT reason_code FROM delete_try ORDER BY charged_revision"
        rows = db.execute(sql)
        return tuple(row[0] for row in rows)


def try_outcomes(place: Site) -> tuple[str, ...]:
    """List the recorded outcome of every charged try, oldest first.

    Ordered as ``try_replies`` orders them.
    """
    with viewed(place.bound.root) as db:
        rows = db.execute("SELECT outcome FROM delete_try ORDER BY charged_revision")
        return tuple(row[0] for row in rows)
