#!/usr/bin/env python3
# Release rental attempts which have an unproven candidate, through public effects.
"""The rental, mark and release are production writes; nothing is inserted by SQL."""

from typing import TYPE_CHECKING

from destroy_support import site
from operation_support import start, update
from returned_adoption_checks import archived
from state_fixtures import committed, viewed
from state_support import ACCOUNT

from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.locks import writer
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.settlement import release_attempt

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from state_fixtures import Bound

    from compute_ops.core.state.attempts import Attempt


def end_rental(bound: Bound, attempt: Attempt, at: int = 2000) -> None:
    """End the failed rental of a released attempt, so that it can be archived."""
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        recover_rental(db, bound.account, attempt.op_id, at)


def released_with(bound: Bound, candidate: str | None) -> Attempt:
    """Release a new unclear instance attempt holding this candidate, if any."""
    with writer(bound.root) as owner:
        sent = start(owner)
        with update(owner) as db:
            mark_unclear(db, ACCOUNT, sent.attempt_id, 3, candidate)
            answer = Settlement(
                sent.attempt_id,
                sent.quote.kind,
                sent.label,
                negative=True,
                decision=ReleaseReason.SETTLEMENT,
            )
            release_attempt(db, ACCOUNT, answer, 3)
    end_rental(bound, sent)
    return sent


def three_releases(parent: Path) -> tuple[Site, list[tuple[str, str | None]]]:
    """Release with candidate 77 and archive it, then with 78 and with none."""
    place = site(parent)
    old = released_with(place.bound, "77")
    archived(place)
    new = released_with(place.bound, "78")
    bare = released_with(place.bound, None)
    kept = [(old.label, "77"), (new.label, "78"), (bare.label, None)]
    return place, sorted(kept)


def release_rows(root: Path) -> list[tuple[str, str | None]]:
    """Return each release's label with the candidate kept with it."""
    with viewed(root) as db:
        sql = "SELECT label, candidate_id FROM attempt_release ORDER BY label"
        return db.execute(sql).fetchall()
