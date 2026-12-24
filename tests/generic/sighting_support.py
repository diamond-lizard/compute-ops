#!/usr/bin/env python3
# Record and read back sightings of instances in a disposable installation.
"""Sightings go through the production write under the real writer."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from destroy_records import instance
from state_fixtures import committed, viewed

from compute_ops.core.state.locks import writer
from compute_ops.core.state.sightings import record_sighting
from compute_ops.core.state.unseen_instances import unseen_instances

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.reported_terms import ReportedTerms
    from compute_ops.core.state.resources import Resource


@dataclass(slots=True)
class Sighted:
    """A sight which counts each read reported to it."""

    recorded: bool = False
    reads: int = 0

    def __call__(self) -> None:
        """Count one read that returned the instance."""
        self.reads += 1

    def report(self, _reported: ReportedTerms) -> None:
        """Ignore the terms; nothing here compares them."""


def seen(place: Site, found: Resource, at: int = 7) -> None:
    """Record that a provider read returned this instance."""
    target = found.target
    bound = place.bound
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        record_sighting(db, target.identity, target.kind, at)


def seen_instance(place: Site) -> Resource:
    """Record a confirmed rental instance which the provider has shown."""
    found = instance(place, unseen=True)
    seen(place, found)
    return found


def unseen(root: Path) -> list[str]:
    """Return the native IDs of the pending unseen instances."""
    with viewed(root) as db:
        return [item.instance.native_id for item in unseen_instances(db)]


def stored(db: sqlite3.Connection, prefix: str = "") -> list[tuple[int, str]]:
    """Return each live or ``history_`` sighting's time with its instance ID."""
    query = (
        f"SELECT s.seen_at, a.result_id FROM {prefix}instance_sighting s "  # noqa: S608
        f"JOIN {prefix}attempt a USING (attempt_id) ORDER BY 2"
    )
    return db.execute(query).fetchall()


def sightings(root: Path) -> list[tuple[int, str]]:
    """Return the installation's current sightings."""
    with viewed(root) as db:
        return stored(db)


def seen_ids(root: Path) -> list[str]:
    """Return the instance IDs with a current sighting."""
    return [native for _, native in sightings(root)]
