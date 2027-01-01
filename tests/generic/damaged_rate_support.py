#!/usr/bin/env python3
# Imported by the damaged instance price tests: a rented instance and its damage.
"""The rental is completed through public effects; only the damage is raw SQL."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING, Final

from bootstrap_watch import completed
from pin_fixtures import bootstrap_pending, usable
from rental_fixtures import running
from restore_preflight_support import active_database
from state_fixtures import committed, viewed

from compute_ops.core.state.locks import writer
from compute_ops.core.state.sightings import record_sighting

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

    from compute_ops.core.state.resources import Resource

UNKNOWN: Final = "unknown (the saved price is damaged)"
_UPDATE: Final = "UPDATE instance_terms SET "
HOURLY: Final = _UPDATE + "hourly_rate = 'x'"
INBOUND: Final = _UPDATE + "inbound_rate = 'x'"
ALL: Final = (
    _UPDATE + "hourly_rate = 'x', inbound_rate = '-1', "
    "outbound_mode = 'published', outbound_rate = 'x', outbound_unit = 'GB'"
)
# Not a price: such a record stays unreadable. Needs ``unchecked``.
DISK: Final = _UPDATE + "disk_gb = 0"
_RATES: Final = (
    "SELECT hourly_rate, inbound_rate, outbound_rate FROM instance_terms UNION ALL "
    "SELECT hourly_rate, inbound_rate, outbound_rate FROM history_instance_terms"
)


def unchecked(root: Path, sql: str) -> None:
    """Damage a value which the database's own checks would refuse."""
    with closing(sqlite3.connect(active_database(root), autocommit=True)) as db:
        db.execute("PRAGMA ignore_check_constraints = ON")
        db.execute(sql)


def saved_rates(root: Path) -> list[tuple[object, ...]]:
    """Return every stored instance rate, current and archived."""
    with viewed(root) as db:
        return [tuple(row) for row in db.execute(_RATES)]


def rented(bound: Bound, native: str = "9") -> Resource:
    """Record a completed rental of a seen instance."""
    with running(bound) as run:
        machine = run.confirm(native)
        usable(run, bootstrap_pending(run, machine), "SHA256:first")
        completed(run, machine)
    target = machine.target
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        record_sighting(db, target.identity, target.kind, run.now)
    return machine
