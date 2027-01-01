#!/usr/bin/env python3
# Imported by the damaged volume price tests: a bought volume and its damage.
"""The rental is completed through public effects; only the damage is raw SQL."""

from typing import TYPE_CHECKING, Final

from attempt_support import FRESH, MOUNT
from bootstrap_watch import completed
from pin_fixtures import bootstrap_pending, usable
from rental_fixtures import running
from state_fixtures import committed, viewed

from compute_ops.core.state.completion import MountEvidence, record_mount
from compute_ops.core.state.locks import writer
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.sightings import record_sighting

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

    from compute_ops.core.state.resources import Resource

_UPDATE: Final = "UPDATE volume_terms SET "
MONTHLY: Final = _UPDATE + "price_per_gb_month = 'x'"
HOURLY: Final = _UPDATE + "quoted_hourly = NULL"
BOTH: Final = _UPDATE + "price_per_gb_month = 'x', quoted_hourly = 'x'"
_PRICES: Final = (
    "SELECT price_per_gb_month, quoted_hourly FROM volume_terms UNION ALL "
    "SELECT price_per_gb_month, quoted_hourly FROM history_volume_terms"
)


def bought(bound: Bound, volume: str = "9", instance: str = "8") -> Resource:
    """Record a completed rental which bought ``volume``, and return its instance."""
    with running(bound, FRESH) as run:
        disk = run.confirm(volume)
        run.dispatch_instance()
        machine = run.confirm(instance)
        usable(run, bootstrap_pending(run, machine), "SHA256:first")
        ends = (machine.target.identity, disk.target.identity)
        proof = MountEvidence(*ends, MOUNT.path, MountLevel.EXACT)
        run.now += 1
        with run.step() as db:
            attempt = machine.attempt_id or ""
            record_mount(db, bound.account, attempt, proof, run.now)
        completed(run, machine)
    target = machine.target
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        record_sighting(db, target.identity, target.kind, run.now)
    return machine


def saved_prices(root: Path) -> list[tuple[object, object]]:
    """Return every stored volume price, current and archived."""
    with viewed(root) as db:
        return [tuple(row) for row in db.execute(_PRICES)]
