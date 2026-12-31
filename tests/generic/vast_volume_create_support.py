#!/usr/bin/env python3
# Imported by the volume creation tests: a rental rig and what it left behind.
"""The wire is scripted in ``vast_volume_create_wire``."""

import sqlite3
from contextlib import closing
from dataclasses import replace
from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit

from rental_selection_support import mounted
from rental_selection_terms_support import ASK
from restore_preflight_support import active_database
from state_fixtures import viewed
from vast_rental_adapter_support import Rig
from vast_volume_create_wire import MADE, Creating
from vast_volume_readiness_support import GuestSsh

from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path

    from vast_rental_wire_support import Wire

FRESH: Final = replace(ASK, policy=mounted(), new_volume_gb=128)
OWNED: Final = ResourceId("vast", str(MADE))
REUSE: Final = replace(ASK, policy=mounted(existing=OWNED))
_HELD: Final = (
    "INSERT INTO resource (provider, kind, native_id, label, provenance, "
    "recorded_at) VALUES (?, ?, ?, ?, ?, 1)"
)


def hold(root: Path) -> None:
    """Record a volume with the new ID, as another record might already."""
    database = active_database(root)
    with closing(sqlite3.connect(database, autocommit=True)) as raw:
        raw.execute(_HELD, ("vast", "volume", str(MADE), "held", "manual"))


def rig_of(parent: Path) -> tuple[Rig, Creating]:
    """Return a rig whose guest mounts volume 55 at the asked path."""
    ssh, wire = GuestSsh(), Creating()
    ssh.root = f"/volumes/V.{MADE}/_data"
    return Rig(parent, wire=wire, ssh=ssh), wire


def reuse_rig(parent: Path) -> tuple[Rig, Creating]:
    """Return a rig which already holds volume 55, free, on the offer's machine."""
    rig, wire = rig_of(parent)
    wire.row = {"id": MADE, "machine_id": 20, "disk_space": 50.0, "status": "active"}
    return rig, wire


def sent(wire: Wire) -> list[tuple[str, str]]:
    """Return every request which changed something, in order."""
    routes = ((r.method, urlsplit(r.url).path) for r in wire.requests)
    return [(method, path) for method, path in routes if method in {"PUT", "DELETE"}]


def attempts(rig: Rig) -> list[tuple[str, str, str | None]]:
    """Return the kind, status and confirmed ID of every creation attempt."""
    query = "SELECT kind, status, result_id FROM attempt ORDER BY kind DESC"
    with viewed(rig.access.root) as db:
        return [tuple(row) for row in db.execute(query)]
