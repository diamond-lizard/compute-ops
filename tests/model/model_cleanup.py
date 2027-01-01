#!/usr/bin/env python3
# Read the latest rental attempt and run one real cleanup call for it.
"""Every delete the call sends is reported as made by the cleanup."""

from typing import TYPE_CHECKING

from create_attempt_support import Lookup
from destroy_support import Naps
from model_refusals import REFUSALS, refused
from state_fixtures import viewed
from state_support import ACCOUNT

from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.state.attempts import read_attempt

if TYPE_CHECKING:
    from model_site import Site

    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.attempts import Attempt

_LATEST = (
    "SELECT attempt_id FROM attempt WHERE ?1 IS NULL OR kind = ?1 "
    "ORDER BY rowid DESC LIMIT 1"
)


def latest(site: Site, kind: str | None) -> Attempt | None:
    """Read the most recent attempt, of one kind if named."""
    with viewed(site.bound.root) as db:
        row = db.execute(_LATEST, (kind,)).fetchone()
        return None if row is None else read_attempt(db, row[0])


def _at_risk(site: Site, label: str) -> list[str]:
    """Name the I2 preconditions which hold for the rental of this label."""
    old, world = site.ledger.preexisting, site.world
    held = []
    if any(key[0] == "volume" and key in old for key in world.live):
        held.append("I2 cleanup beside a pre-existing volume")
    own = (key for key, name in world.live.items() if name == label)
    if any(world.attached.get(key) in old for key in own):
        held.append("I2 cleanup of a rental using a pre-existing volume")
    return held


def sweep(site: Site, run: RentalRun, original: Unresolved | None) -> None:
    """Run one cleanup call against the scripted account."""
    at_risk = _at_risk(site, run.attempt.label)
    site.world.origin = "cleanup"
    sent = len(site.world.sends)
    resolved = Resolved(site.world, ACCOUNT)
    lookup = Lookup([site.world.look])
    try:
        cleanup_rental(run, lookup, resolved, Naps(), original=original)
    except REFUSALS as error:
        refused(site, "cleanup", error)
    finally:
        if len(site.world.sends) > sent:
            site.seen.update(["cleanup sent", *at_risk])
